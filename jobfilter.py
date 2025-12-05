import imaplib
import email
from email.header import decode_header
import re
from bs4 import BeautifulSoup
import smtplib
from email.mime.text import MIMEText
from datetime import datetime
import os
import json

with open("config.json", "r") as f:
    config = json.load(f)

IMAP_SERVER = config["IMAP_SERVER"]
EMAIL_ACCOUNT = config["EMAIL_ACCOUNT"]
PASSWORD = config["PASSWORD"]

SMTP_SERVER = config["SMTP_SERVER"]
SMTP_PORT = config["SMTP_PORT"]
SMTP_USER = EMAIL_ACCOUNT
SMTP_PASSWORD = PASSWORD

SEND_TO = config["SEND_TO"]
OUTPUT_FILE= "mached_jobs.txt"

KEYWORD_INCLUDE = config["KEYWORDS_INCLUDE"]
KEYWORD_EXCLUDE = config["KEYWORDS_EXCLUDE"]

MAILBOX = config["MAILBOX"]
MIN_JOBS_TO_EMAIL = config["MIN_JOBS_TO_EMAIL"]

def decode_subject(subject):
    decoded = decode_header(subject)
    txt = ""
    for part, enc in decoded:
        if isInstance(part, bytes):
            txt += part.decode(enc or "utf-8", errors="ignore")
        else:
            txt += part
    return txt.lower()

def matches_keywords(title):
    title_l = title.lower()
    if not any(include in title_l for include in KEYWORD_INCLUDE):
        return False
    if any(exclude in title_l for exclude in KEYWORD_EXCLUDE):
        return False
    return True

def extract_job_titles_from_html(html):
    soup = BeautifulSoup(html, "html.parser")
    titles =  []

    for td in soup.find_all("td"):
        a = td.find("a")
        if not a:
             continue
        title = a.get_text(" ", strip=True)
        if not title or len(title) > 80:
            continue

        if matches_keywords(title):
            titles.append(title)
    return titles

def send_email_notification(job_titles):
    body = "TLDR of available positions:\n\n"
    body += "\n".join(f"- {title}" for title in job_titles)
    msg = MIMEText(body)
    msg["Subject"] = "Duunivahti TLDR"
    msg["From"] = SMTP_USER
    msg["To"] = SEND_TO

    with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as s:
        s.starttls()
        s.login(SMTP_USER, SMTP_PASSWORD)
        s.send_message(msg)

def main():
    try:
        mail = imaplib.IMAP4_SSL(IMAP_SERVER)
        mail.login(EMAIL_ACCOUNT, PASSWORD)
        mail.select(MAILBOX)
        status, messages = mail.search(None, 'UNSEEN FROM "duunitori"')
        if status != "OK":
            return
        all_titles = []
        for num in messages[0].split():
            _, msg_data = mail.fetch(num, "(RFC822)")
            msg = email.message_from_bytes(msg_data[0][1])

            html_body = None
            if msg.is_multipart():
                for part in msg.walk():
                    if part.get_content_type() == "text/html":
                        html_body = part.get_payload(decode=True).decode("utf-8", errors="ignore")
            else:
                if msg.get_content_type() == "text/html":
                    html_body = msg.get_payload(decode=True).decode("utf-8", errors="ignore")
            
            if html_body:
                titles = extract_job_titles_from_html(html_body)
                all_titles.extend(titles)
        unique_titles = list(dict.fromkeys(all_titles))
        if len(unique_titles) >= MIN_JOBS_TO_EMAIL:
            send_email_notification(all_titles)
        
        mail.logout()
    except Exception as e:
        print("Error:", e)

if __name__ == "__main__":
    main()
