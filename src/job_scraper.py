import os
import json
import requests
#import google.generativeai as genai
from bs4 import BeautifulSoup
from bs4 import FeatureNotFound
from xml.etree import ElementTree

# --- Configuration ---
WEBHOOK_URL = os.getenv("WEBHOOK_URL")
#GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
DATA_FILE = "seen_jobs.json"

# Your professional profile for the Agent
MY_PROFILE = """
I am a Data Professional experienced in Python, SQL, and Azure/AWS. 
I am looking for Data Engineer, Analytics Engineer, or Senior Data Analyst roles. 
Prefer NHS Band 7, 8a, or 8b. I am not interested in basic data entry or Excel-only roles.
"""

# Setup Gemini
#genai.configure(api_key=GEMINI_API_KEY)
#model = genai.GenerativeModel('gemini-1.5-flash')

def load_seen_jobs():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r") as f:
                return json.load(f)
        except:
            return []
    return []

def save_seen_jobs(seen_ids):
    with open(DATA_FILE, "w") as f:
        json.dump(seen_ids, f, indent=4)

def ask_agent(title, description):
    """Uses Gemini to filter and summarize the job."""
    prompt = f"""
    Act as a career scout. Profile: {MY_PROFILE}
    Job Title: {title}
    Description snippet: {description[:2500]}
    
    Task:
    1. Decision: YES or NO (does it match the profile?)
    2. Summary: One short sentence on why.
    3. Details: Salary and Location if found.
    
    Return in this exact format: DECISION | SUMMARY | DETAILS
    """
    try:
        response = model.generate_content(prompt)
        return response.text.strip()
    except Exception as e:
        return f"ERROR | AI failed: {e} | N/A"

def send_notification(job_title, job_url, agent_feedback):
    decision, summary, details = agent_feedback.split("|")
    
    if "YES" in decision.upper():
        payload = {
            "content": f"🚀 **New Match Found!**\n"
                       f"**Role:** {job_title}\n"
                       f"**AI Insight:** {summary}\n"
                       f"**Info:** {details}\n"
                       f"**Link:** {job_url}"
        }
        requests.post(WEBHOOK_URL, json=payload)

def check_nhs():
    print("Checking NHS Jobs...")
    # Keyword 'Data', Pay range roughly Band 7-8b
    url = "https://www.jobs.nhs.uk/api/v1/search_xml?keyword=Data&pay_range=45000-80000"
    
    try:
        response = requests.get(url, timeout=20)
        print(response)
        response.raise_for_status()
        #print(response.content)
        print("   ")

        try:
            soup = BeautifulSoup(response.content, "xml")
            #print("soup",soup)
            vacancies = soup.find_all("vacancyDetails")
            print(vacancies)
            jobs = []
            for job in vacancies:
                job_id_tag = job.find("id")
                title_tag = job.find("title")
                link_tag = job.find("url")
                desc_tag = job.find("description")

                if not (job_id_tag and title_tag and link_tag):
                    continue

                jobs.append(
                    {
                        "job_id": job_id_tag.text.strip(),
                        "title": title_tag.text.strip(),
                        "link": link_tag.text.strip(),
                        "desc": desc_tag.text.strip() if desc_tag and desc_tag.text else "No description",
                    }
                )
        except FeatureNotFound:
            print("XML parser not found. Falling back to ElementTree.")
            root = ElementTree.fromstring(response.content)
            #print(root)
            jobs = []
            for job in root.findall(".//vacancyDetails"):
                job_id = job.findtext("id")
                title = job.findtext("title")
                link = job.findtext("url")
                desc = job.findtext("description") or "No description"
                if not (job_id and title and link):
                    continue
                jobs.append({
                    "job_id": job_id.strip(),
                    "title": title.strip(),
                    "link": link.strip(),
                    "desc": desc.strip(),
                })

        seen_ids = load_seen_jobs()
        new_ids = []

        for job in jobs:
            if job["job_id"] not in seen_ids:
                print(f"Analyzing: {job['title']}")
                #feedback = ask_agent(job["title"], job["desc"])
                #send_notification(job["title"], job["link"], feedback)
                new_ids.append(job["job_id"])

        return new_ids
    except Exception as e:
        print(f"Error checking NHS: {e}")
        return []

if __name__ == "__main__":
    new_nhs = check_nhs()
    # Placeholder for Civil Service later: 
    # new_cs = check_civil_service()
    
    if new_nhs:
        all_seen = load_seen_jobs() + new_nhs
        save_seen_jobs(all_seen)
        print(f"Finished. {len(new_nhs)} new jobs processed.")
    else:
        print("No new jobs found.")