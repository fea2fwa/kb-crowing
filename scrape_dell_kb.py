import requests
from bs4 import BeautifulSoup
import argparse
import sys
import time
import os
import json

def _extract_article_details(soup):
    """
    Extracts title, body text, and affected products from a BeautifulSoup object.

    Args:
        soup (BeautifulSoup): The BeautifulSoup object of the parsed HTML.

    Returns:
        dict: A dictionary containing 'title', 'body_text', and 'affected_products'.
              Returns None if critical elements are not found.
    """
    # 1. タイトルの抽出
    # 記事のタイトルは通常、<title>タグまたは<h1>タグにあります。
    # まず<h1>タグを探し、見つからなければ<title>タグを使用します。
    title_tag = soup.find('h1', class_='article-title') # DellのKBページでよく見られるクラス
    if not title_tag:
        title_tag = soup.find('h1')
    
    title = title_tag.get_text(strip=True) if title_tag else soup.title.get_text(strip=True) if soup.title else "タイトルなし"

    # 2. 本文の抽出
    # 以前のスクリプトで特定した 'article-content' IDを持つdivを探します。
    article_content_div = soup.find('div', id='article-content')
    body_text = ""
    if article_content_div:
        # テキストを抽出する際に、改行で区切り、余分な空白を削除します。
        body_text = article_content_div.get_text(separator='\n', strip=True)
    else:
        # フォールバックとしてbody全体のテキストを試みる
        # print("警告: 'article-content' IDを持つ本文コンテナが見つかりませんでした。") # デバッグ用
        body_text = soup.body.get_text(separator='\n', strip=True) if soup.body else "本文なし"

    # 3. Affected Productsの抽出
    affected_products = []
    # "Affected Products"というテキストを含む見出しタグを探します。
    # h2, h3, h4など、複数の見出しレベルを考慮します。
    # また、日本語の「対象製品」なども考慮します。
    keywords = ["Affected Products", "対象製品", "Applies to"]
    
    found_products_section = False
    for tag_name in ['h2', 'h3', 'h4']:
        for keyword in keywords:
            # キーワードを含む見出しタグを探す
            heading = soup.find(tag_name, string=lambda text: text and keyword.lower() in text.lower())
            if heading:
                found_products_section = True
                # 見出しの次の兄弟要素から情報を収集します。
                # リスト、段落、または他のテキストブロックが続く可能性があります。
                current_element = heading.find_next_sibling()
                while current_element and current_element.name not in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                    if current_element.name in ['ul', 'ol']:
                        for item in current_element.find_all('li'):
                            product_name = item.get_text(strip=True)
                            if product_name:
                                affected_products.append(product_name)
                    elif current_element.name == 'p':
                        product_info = current_element.get_text(strip=True)
                        if product_info:
                            affected_products.append(product_info)
                    # 他のタグタイプも必要に応じて追加
                    current_element = current_element.find_next_sibling()
                break # キーワードが見つかったらループを抜ける
        if found_products_section: # 見出しが見つかったらタグ名のループも抜ける
            break

    return {
        'title': title,
        'body_text': body_text,
        'affected_products': affected_products
    }


def scrape_dell_kb(start_id, end_id, output_file):
    """
    Scrapes Dell Knowledge Base articles within a given ID range.
    Extracts title, body text, and affected products.

    Args:
        start_id (int): The starting 9-digit article ID.
        end_id (int): The ending 9-digit article ID.
    """
    BASE_URL = "https://www.dell.com/support/kbdoc/en-us/"
    
    print(f"Starting to scrape from article ID {start_id} to {end_id}.")
    print(f"Results will be saved to {output_file}.")

    with open(output_file, "a", encoding="utf-8") as f:
        f.write('[\n')
        first_entry = True
        for article_id in range(start_id, end_id + 1):
            # Format the article_id to be a 9-digit string if it's not already
            # This handles the case where the user might input a number without leading zeros
            formatted_id = str(article_id).zfill(9)
            url = f"{BASE_URL}{formatted_id}"
            
            print(f"\nAttempting to scrape: {url}")

            try:
                # Set a timeout to prevent hanging on unresponsive requests
                response = requests.get(url, timeout=15)

                # Check for HTTP errors like 404, 500, etc.
                response.raise_for_status()

                # Parse the HTML content
                soup = BeautifulSoup(response.content, "html.parser")

                # Create a dictionary to hold the article data
                article_data = {
                    "URL": url # Add the URL to the dictionary
                }

                title_tag = soup.find(id="detailTitle")
                if title_tag:
                    article_data["Title"] = title_tag.get_text(strip=True)

                summary_tag = soup.find("h2", class_="mobilemb")
                if summary_tag:
                    article_data["Summary"] = summary_tag.get_text(separator=" ", strip=True)

                instructions_tag = soup.find("div", class_="content-heading_details")
                if instructions_tag:
                    article_data["Instructions"] = instructions_tag.get_text(separator="\n", strip=True)

                cause_tag = soup.find(id="cause")
                if cause_tag:
                    article_data["Cause"] = cause_tag.find_next_sibling("div", class_="content-heading_details").get_text(separator="\n", strip=True)

                resolution_tag = soup.find(id="resolution")
                if resolution_tag:
                    article_data["Resolution"] = resolution_tag.find_next_sibling("div", class_="content-heading_details").get_text(separator="\n", strip=True)

                additional_info_tag = soup.find(id="additionalinformation")
                if additional_info_tag:
                    article_data["Additional Information"] = additional_info_tag.find_next_sibling("div", class_="content-heading_details").get_text(separator="\n", strip=True)

                affected_product_tag = soup.find(id="AffectedProduct")
                if affected_product_tag:
                    affected_product_span = affected_product_tag.find_next("span")
                    if affected_product_span:
                        article_data["Affected Products"] = affected_product_span.get_text(separator="\n", strip=True)

                # Write the JSON object to the file
                if article_data:
                    if not first_entry:
                        f.write(',\n')
                    json.dump(article_data, f, ensure_ascii=False, indent=4)
                    first_entry = False
                    print(f"  [SUCCESS] Scraped and saved JSON content from {url}")
                else:
                    print(f"  [WARNING] Could not extract any content for {url}. Skipping.")


            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 404:
                    print(f"  [INFO] Article not found (404): {url}. Skipping.")
                else:
                    print(f"  [ERROR] HTTP error {e.response.status_code} for {url}. Skipping.")
            except requests.exceptions.RequestException as e:
                # Handles connection errors, timeouts, etc.
                print(f"  [ERROR] Failed to connect to {url}. Error: {e}. Skipping.")
            
            # A small delay to be respectful to the server
            time.sleep(0.5)

        f.write('\n]')

    print(f"\nScraping complete. All data saved to {output_file}.")

def main():
    """Main function to parse arguments and run the scraper."""
    parser = argparse.ArgumentParser(
        description="Scrape text from Dell Knowledge Base articles by providing a range of 9-digit IDs."
    )
    parser.add_argument(
        "start_id", 
        type=int, 
        help="The starting 9-digit article ID."
    )
    parser.add_argument(
        "end_id", 
        type=int, 
        help="The ending 9-digit article ID."
    )

    args = parser.parse_args()

    # Validate that the IDs are up to 9 digits (0 to 999999999)
    if not (0 <= args.start_id <= 999999999) or \
       not (0 <= args.end_id <= 999999999):
        print("Error: Both start and end IDs must be numbers between 0 and 999999999.", file=sys.stderr)
        sys.exit(1)

    if args.start_id > args.end_id:
        print("Error: The start ID cannot be greater than the end ID.", file=sys.stderr)
        sys.exit(1)

    # Generate the output filename
    from datetime import datetime
    date_str = datetime.now().strftime("%d%m%Y")
    output_filename = f"dell-open-kb_{str(args.start_id).zfill(9)}-{str(args.end_id).zfill(9)}_{date_str}.json"

    scrape_dell_kb(args.start_id, args.end_id, output_filename)

if __name__ == "__main__":
    main()