import requests
import pandas as pd
import time

baseurl = "https://rickandmortyapi.com/api/"
endpoint = "character/"

def fetch_page(baseurl, endpoint, page):
    """Fetches a specific page from the API."""
    url = baseurl + endpoint
    response = requests.get(url, params={'page': page})
    response.raise_for_status() 
    return response.json()

def get_pages(response):
    """Returns the total number of pages."""
    return response['info']['pages']

def parse_json(response):
    """Extracts the desired fields from the JSON response."""
    charlist = []
    for item in response['results']:
        char = {
            'id': item['id'],
            'name': item['name'], 
            'no_e': len(item['episode']),
        }
        charlist.append(char)
    return charlist 

if __name__ == '__main__':
    mainlist = []
    
    print("Fetching page 1...")
    initial_data = fetch_page(baseurl, endpoint, 1)
    total_pages = get_pages(initial_data)
    
    mainlist.extend(parse_json(initial_data))
    
    for x in range(2, total_pages + 1):
        print(f"Fetching page {x}...")
        page_data = fetch_page(baseurl, endpoint, x)
        mainlist.extend(parse_json(page_data))
        
        
        time.sleep(1) 

    df = pd.DataFrame(mainlist)
    df.to_csv('charlist.csv', index=False)
    print("Data successfully saved to charlist.csv!")

