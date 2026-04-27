import requests
from html.parser import HTMLParser
from urllib.parse import urljoin
import re

class ApacheDirectoryParser(HTMLParser):
    def __init__(self, base_url):
        super().__init__()
        self.base_url = base_url
        self.files = []
        self.seen_hrefs = set()
        self.last_file = None
        self.in_link = False

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            attrs_dict = dict(attrs)
            href = attrs_dict.get("href")
            
            # Reset metadata context for any new link encountered
            self.last_file = None
            self.in_link = False

            # Simplified rule: contains "access", 8 digits, ends with ".bz2"
            if href and "access" in href.lower() and href.endswith(".bz2") and re.search(r"\d{8}", href):
                if href in self.seen_hrefs:
                    return
                
                self.seen_hrefs.add(href)
                file_info = {
                    "name": href,
                    "url": urljoin(self.base_url, href),
                    "size": "---",
                    "date": "---"
                }
                self.files.append(file_info)
                self.last_file = file_info
                self.in_link = True

    def handle_endtag(self, tag):
        if tag == "a":
            self.in_link = False

    def handle_data(self, data):
        if not self.in_link and self.last_file:
            # Simple heuristic for size and date in Apache listing
            # Example line: <a href="file">file</a> 2025-01-15 10:00 1.2M
            
            # Clean data from leading/trailing whitespace but keep internal spaces for parsing
            clean_data = data.strip()
            if not clean_data:
                return

            # Match date YYYY-MM-DD HH:MM
            date_match = re.search(r"(\d{4}-\d{2}-\d{2}\s\d{2}:\d{2})", data)
            if date_match:
                self.last_file["date"] = date_match.group(1)
            
            # Match size: integer optionally followed by .digit and K/M/G/blank
            # We look for something that looks like a file size at the end of the string or before a space
            size_match = re.search(r"\b(\d+\.?\d*[KMG]?)\b", clean_data)
            if size_match:
                # If we haven't found a date yet, or this is a different part of the string
                # We update the size. In Apache listing, size is often the last column.
                self.last_file["size"] = size_match.group(1)

def list_remote_files(url, username, password):
    response = requests.get(url, auth=(username, password))
    response.raise_for_status()
    
    parser = ApacheDirectoryParser(url)
    parser.feed(response.text)
    return parser.files

def download_file_stream(url, username, password):
    response = requests.get(url, auth=(username, password), stream=True)
    response.raise_for_status()
    return response.raw
