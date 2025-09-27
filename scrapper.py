import pandas as pd
import requests
import time
import re
import random
from datetime import datetime

class SerperAPIExecutiveExtractor:
    def __init__(self):
        # Your actual API key embedded
        # IMPORTANT: Replace with your new API key if the old one expires.
        self.api_key = "Your API Key" 
        self.base_url = 'https://google.serper.dev/search'
        self.headers = {
            'X-API-KEY': self.api_key,
            'Content-Type': 'application/json'
        }
        
        # Patterns for extraction
        self.email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        self.phone_pattern = r'(\+91[-.\s]?)?[6-9]\d{9}'
        self.executive_titles = ['CEO', 'CTO', 'CFO', 'Founder', 'Co-Founder', 'Director', 'President', 'VP', 'Managing Director']
    
    def search_serper(self, query, num_results=10):
        """Search using Serper.dev API"""
        payload = {"q": query, "gl": "in", "hl": "en", "num": num_results}
        try:
            response = requests.post(self.base_url, headers=self.headers, json=payload)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"API request failed: {e}")
            return None

    def calculate_confidence(self, url, name, title, email):
        """Calculate confidence score. Location logic has been removed for universal use."""
        score = 0
        if 'linkedin.com' in url:
            score += 4
        if title:
            score += 3
        if name and len(name.split()) >= 2:
            score += 2
        if email:
            score += 2
        return min(score, 10)

    def extract_info_from_snippet(self, company, snippet, url):
        """Extract information from a single search result snippet."""
        name, title, email, phone = None, None, None, None
        
        # Simple extraction logic
        for exec_title in self.executive_titles:
            if exec_title.lower() in snippet['title'].lower() or exec_title.lower() in snippet['snippet'].lower():
                title = exec_title
                match = re.search(r'([A-Z][a-z]+(?:\s[A-Z][a-z]+)+)', snippet['title'])
                if match:
                    name = match.group(0).strip()
                break
        
        found_emails = re.findall(self.email_pattern, snippet['snippet'])
        if found_emails:
            email = found_emails[0]
            
        found_phones = re.findall(self.phone_pattern, snippet['snippet'])
        if found_phones:
            phone = found_phones[0]

        confidence = self.calculate_confidence(url.lower(), name, title, email)
        
        # ** FIXED COLUMN NAMES **
        # This dictionary now uses the exact headers your EmailGen.py script needs.
        return {
            'Company': company,
            'Executive_Name': name or "Not Found",
            'Executive_Title': title or "Not Found",
            'Email': email or "Not Found",
            'Phone': phone or "Not Found",
            'Source_URL': url,
            'Confidence_Score': confidence
        }

    def process_company(self, company_name):
        """Process a single company to find executives."""
        print(f"🔍 Searching for '{company_name}'...")
        query = f'"{company_name}" executive team OR contact linkedin india'
        results = self.search_serper(query)
        
        if not results or 'organic' not in results:
            return []
            
        extracted_executives = []
        for item in results['organic']:
            executive_info = self.extract_info_from_snippet(company_name, item, item['link'])
            if executive_info['Executive_Title'] != "Not Found":
                extracted_executives.append(executive_info)
        
        time.sleep(random.uniform(1.5, 2.5))
        return extracted_executives

    def process_all_companies(self, filepath):
        """Process an Excel or CSV file of company names."""
        try:
            if filepath.endswith('.xlsx'):
                df = pd.read_excel(filepath)
            else:
                df = pd.read_csv(filepath)
        except FileNotFoundError:
            print(f"❌ Error: File not found at '{filepath}'")
            return

        all_executives = []
        failed_companies = []
        
        # Changed 'Company Name' to 'Company' to match EmailGen.py input
        if 'Company' not in df.columns:
            print("❌ Error: Input file must have a column named 'Company'")
            return
            
        total_companies = len(df)
        for i, row in df.iterrows():
            company = row['Company']
            if pd.isna(company):
                continue

            executives = self.process_company(company)
            if executives:
                all_executives.extend(executives)
            else:
                failed_companies.append(company)
            
            print(f"Progress: {i+1}/{total_companies} companies processed.")

        self.save_results(all_executives, failed_companies)
        self.print_final_report(all_executives, failed_companies, total_companies)

    def save_results(self, executives, failed_companies):
        """Save results to Excel files."""
        if executives:
            df_execs = pd.DataFrame(executives)
            df_execs.to_excel("executives_output.xlsx", index=False)
            print("\n✅ Executive data saved to 'executives_output.xlsx'")
        
        if failed_companies:
            df_failed = pd.DataFrame(failed_companies, columns=['Company'])
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"failed_companies_{timestamp}.xlsx"
            df_failed.to_excel(filename, index=False)
            print(f"📝 {len(failed_companies)} failed companies saved to {filename}")
    
    def print_final_report(self, executives, failed_companies, total_companies):
        """Print comprehensive final report."""
        successful_companies = len(set(exec['Company'] for exec in executives))
        emails_found = sum(1 for exec in executives if exec['Email'] != "Not Found")
        phones_found = sum(1 for exec in executives if exec['Phone'] != "Not Found")
        
        print("\n" + "="*60)
        print("🔑 SERPER.DEV EXECUTIVE EXTRACTION REPORT")
        print("="*60)
        print(f"📊 Total companies processed: {total_companies}")
        print(f"✅ Companies with results: {successful_companies}")
        print(f"❌ Companies without results: {len(failed_companies)}")
        if total_companies > 0:
            print(f"📈 Success rate: {(successful_companies/total_companies)*100:.1f}%")
        print(f"👥 Total executives found: {len(executives)}")
        print(f"📧 Email addresses found: {emails_found}")
        print(f"📱 Phone numbers found: {phones_found}")

# Main execution
def main():
    print("🔑 Starting Serper.dev Executive Extraction...")
    
    extractor = SerperAPIExecutiveExtractor()
    # ** IMPORTANT: Make sure your input file name is correct here **
    extractor.process_all_companies(r"techbehemoths.xlsx") 

if __name__ == "__main__":
    main()
