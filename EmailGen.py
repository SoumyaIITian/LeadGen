import pandas as pd
import re
import time
import concurrent.futures
from threading import Lock
import os

# --- Configuration: CHANGE THESE VALUES ---
# Specify your input file (can be .csv or .xlsx)
INPUT_FILE = "executives_output.xlsx" 
# Specify the desired name for your output file
OUTPUT_FILE = "generated_emails_output.xlsx"

# Specify the column names from your input file
COMPANY_COLUMN = 'Company'
NAME_COLUMN = 'Executive_Name'
TITLE_COLUMN = 'Executive_Title'
EMAIL_COLUMN = 'Email' # Column with existing emails (can be empty)
# --- End of Configuration ---


# Global variables for thread safety
progress_lock = Lock()
processed_count = 0
total_records = 0

def clean_company_name(company_name):
    """Clean company name to generate potential domains."""
    if pd.isna(company_name):
        return []
    
    company = str(company_name).lower()
    # Remove common suffixes and clean the name
    company = re.sub(r'\b(pvt\.?|ltd\.?|private|limited|inc\.?|corp\.?|llp|llc|technologies|solutions|services|systems|infotech)\b', '', company)
    company = re.sub(r'\s+', '', company)
    company = re.sub(r'[^a-zA-Z0-9]', '', company)
    
    if len(company) < 2:
        return []
    
    # Generate potential domains
    return [f"{company}.com", f"{company}.in", f"{company}.co.in"]

def generate_email_patterns(name, domains):
    """Generate common email patterns for a person."""
    if pd.isna(name) or not domains:
        return []
    
    name_parts = str(name).lower().split()
    if not name_parts:
        return []
    
    first_name = re.sub(r'[^a-zA-Z]', '', name_parts[0])
    last_name = re.sub(r'[^a-zA-Z]', '', name_parts[-1]) if len(name_parts) > 1 else ""
    
    if not first_name:
        return []
    
    patterns = []
    for domain in domains:
        # Common professional email formats
        email_formats = [
            f"{first_name}@{domain}",
            f"{first_name}.{last_name}@{domain}" if last_name else None,
            f"{first_name}{last_name}@{domain}" if last_name else None,
            f"{first_name[0]}{last_name}@{domain}" if last_name else None,
            f"info@{domain}",
            f"contact@{domain}",
            f"ceo@{domain}"
        ]
        patterns.extend([p for p in email_formats if p])
    
    return list(set(patterns))

def process_single_record(record_data):
    """Processes a single row from the input file to generate emails."""
    global processed_count
    
    index, row = record_data
    
    # Use the column names defined in the configuration
    company = row.get(COMPANY_COLUMN, '')
    name = row.get(NAME_COLUMN, '')
    existing_email = row.get(EMAIL_COLUMN, '')
    
    if pd.isna(name) or pd.isna(company):
        return None
    
    # If a valid email already exists, use it
    if pd.notna(existing_email) and '@' in str(existing_email):
        result = {
            'Company': company,
            'Executive_Name': name,
            'Executive_Title': row.get(TITLE_COLUMN, ''),
            'Generated_Emails': [existing_email],
            'Confidence_Scores': [10] # Highest confidence for existing emails
        }
    else:
        # Generate domains and email patterns
        domains = clean_company_name(company)
        email_patterns = generate_email_patterns(name, domains)
        
        # Simple confidence scoring
        confidence_scores = []
        for pattern in email_patterns:
            confidence = 5
            if first_name := (str(name).lower().split()[0] if str(name).strip() else None):
                if first_name in pattern:
                    confidence = 8
                if len(str(name).split()) > 1 and str(name).lower().split()[-1] in pattern:
                    confidence = 9
            confidence_scores.append(confidence)

        # Sort by confidence
        sorted_patterns = sorted(zip(email_patterns, confidence_scores), key=lambda x: x[1], reverse=True)
        
        result = {
            'Company': company,
            'Executive_Name': name,
            'Executive_Title': row.get(TITLE_COLUMN, ''),
            'Generated_Emails': [p[0] for p in sorted_patterns[:10]], # Top 10
            'Confidence_Scores': [p[1] for p in sorted_patterns[:10]]
        }

    # Update progress safely
    with progress_lock:
        processed_count += 1
        if processed_count % 50 == 0 or processed_count == total_records:
            print(f"⏳ Processed {processed_count}/{total_records} records...")
    
    return result

def main():
    """Main execution function."""
    global total_records
    
    print("🚀 Starting Email Generation Script...")
    
    try:
        start_time = time.time()
        
        # Load the dataset based on file extension
        print(f"📂 Loading dataset from '{INPUT_FILE}'...")
        file_extension = os.path.splitext(INPUT_FILE)[1].lower()
        if file_extension == '.csv':
            df = pd.read_csv(INPUT_FILE)
        elif file_extension == '.xlsx':
            df = pd.read_excel(INPUT_FILE)
        else:
            print(f"❌ Error: Unsupported file type '{file_extension}'. Please use .csv or .xlsx.")
            return
            
        total_records = len(df)
        print(f"📊 Found {total_records} records to process.")
        
        # Prepare data for multithreading
        record_data = list(df.iterrows())
        results = []
        
        # Process records in parallel
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
            future_to_record = {executor.submit(process_single_record, record): record for record in record_data}
            for future in concurrent.futures.as_completed(future_to_record):
                result = future.result()
                if result:
                    results.append(result)
        
        # Export results to a new Excel file
        print("📝 Exporting results...")
        output_data = []
        for res in results:
            row_data = {
                'Company': res['Company'],
                'Executive_Name': res['Executive_Name'],
                'Executive_Title': res['Executive_Title'],
            }
            # Add top 5 predictions as separate columns
            for i in range(5):
                if i < len(res['Generated_Emails']):
                    row_data[f'Email_{i+1}'] = res['Generated_Emails'][i]
                    row_data[f'Confidence_{i+1}'] = res['Confidence_Scores'][i]
                else:
                    row_data[f'Email_{i+1}'] = ''
                    row_data[f'Confidence_{i+1}'] = 0
            output_data.append(row_data)

        df_results = pd.DataFrame(output_data)
        df_results.to_excel(OUTPUT_FILE, index=False)
        
        end_time = time.time()
        
        print("\n📈 PROCESSING COMPLETE!")
        print(f"⏱️  Total time: {end_time - start_time:.2f} seconds")
        print(f"✅ Results for {len(df_results)} records saved to '{OUTPUT_FILE}'")
        
    except Exception as e:
        print(f"❌ An unexpected error occurred: {str(e)}")

if __name__ == "__main__":
    main()
