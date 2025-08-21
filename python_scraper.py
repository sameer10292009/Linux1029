#!/usr/bin/env python3
"""
ElectronComponents.com Web Scraper
Advanced web scraping with Selenium and BeautifulSoup
"""

import sys
import json
import time
import logging
import argparse
from datetime import datetime
from typing import Dict, List, Optional, Any
from urllib.parse import urljoin, urlparse
import xml.etree.ElementTree as ET

import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, WebDriverException

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)

class ElectronComponentsScraper:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.base_url = "https://www.electroncomponents.com"
        self.session = requests.Session()
        self.driver = None
        self.scraped_urls = set()
        
        # Configure session headers
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })

    def setup_driver(self):
        """Initialize Selenium WebDriver with appropriate options."""
        try:
            chrome_options = Options()
            chrome_options.add_argument("--headless")
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--window-size=1920,1080")
            chrome_options.binary_location = "/nix/store/*/bin/chromium"
            if self.config.get('headlessMode', True):
                chrome_options.add_argument('--headless')
            
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-gpu')
            chrome_options.add_argument('--window-size=1920,1080')
            chrome_options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
            
            self.driver = webdriver.Chrome(options=chrome_options)
            self.driver.set_page_load_timeout(self.config.get('timeout', 30))
            
            logger.info(f"WebDriver initialized with headless mode: {self.config.get('headlessMode', True)}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize WebDriver: {e}")
            return False

    def get_sitemap_urls(self) -> List[str]:
        """Extract product URLs from sitemap.xml."""
        try:
            sitemap_url = f"{self.base_url}/sitemap.xml"
            logger.info(f"Fetching sitemap from: {sitemap_url}")
            
            response = self.session.get(sitemap_url, timeout=30)
            response.raise_for_status()
            
            # Parse XML
            root = ET.fromstring(response.content)
            
            # Handle both regular sitemap and sitemap index
            urls = []
            
            # Check for sitemap index
            if root.tag.endswith('sitemapindex'):
                for sitemap in root:
                    if sitemap.tag.endswith('sitemap'):
                        loc = sitemap.find('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                        if loc is not None:
                            # Fetch individual sitemap
                            sub_urls = self.get_urls_from_sitemap(loc.text)
                            urls.extend(sub_urls)
            else:
                # Regular sitemap
                for url_element in root:
                    if url_element.tag.endswith('url'):
                        loc = url_element.find('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                        if loc is not None:
                            urls.append(loc.text)
            
            # Filter for product URLs
            product_urls = [url for url in urls if self.is_product_url(url)]
            
            logger.info(f"Found {len(product_urls)} product URLs in sitemap")
            return product_urls[:self.config.get('maxPages', 10000)]
            
        except Exception as e:
            logger.error(f"Failed to fetch sitemap: {e}")
            return []

    def get_urls_from_sitemap(self, sitemap_url: str) -> List[str]:
        """Get URLs from individual sitemap."""
        try:
            response = self.session.get(sitemap_url, timeout=30)
            response.raise_for_status()
            
            root = ET.fromstring(response.content)
            urls = []
            
            for url_element in root:
                if url_element.tag.endswith('url'):
                    loc = url_element.find('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                    if loc is not None:
                        urls.append(loc.text)
            
            return urls
            
        except Exception as e:
            logger.warning(f"Failed to fetch sitemap {sitemap_url}: {e}")
            return []

    def is_product_url(self, url: str) -> bool:
        """Check if URL is a product page."""
        # ElectronComponents.com product URL patterns
        product_indicators = [
            '/product/',
            # Add more patterns based on actual URL structure
        ]
        
        # Exclude non-product pages
        exclusions = [
            '/index.php?route=information/',
            '/index.php?route=account/',
            '/index.php?route=checkout/',
            '/sitemap.xml',
            '/robots.txt',
        ]
        
        # Check exclusions first
        for exclusion in exclusions:
            if exclusion in url:
                return False
        
        # If URL doesn't match common patterns, consider it a potential product
        # This is more inclusive to catch all product pages
        return not any(excl in url for excl in ['/information/', '/account/', '/checkout/'])

    def scrape_product(self, url: str) -> Optional[Dict[str, Any]]:
        """Scrape individual product page."""
        if url in self.scraped_urls:
            logger.info(f"URL already scraped: {url}")
            return None
            
        try:
            # Use requests first for faster parsing
            response = self.session.get(url, timeout=self.config.get('timeout', 30))
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract product data
            product_data = self.extract_product_data(soup, url)
            
            # If JavaScript is required and enabled, use Selenium
            if self.config.get('enableJavascript', False) and not product_data.get('name'):
                product_data = self.scrape_with_selenium(url)
            
            if product_data and product_data.get('name'):
                self.scraped_urls.add(url)
                logger.info(f"Successfully scraped: {product_data.get('name')} - {product_data.get('price')}")
                return product_data
            else:
                logger.warning(f"No product data found for: {url}")
                return None
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed for {url}: {e}")
            return None
        except Exception as e:
            logger.error(f"Failed to scrape {url}: {e}")
            return None

    def extract_product_data(self, soup: BeautifulSoup, url: str) -> Dict[str, Any]:
        """Extract product data from BeautifulSoup object."""
        product = {
            'url': url,
            'name': '',
            'price': '',
            'originalPrice': '',
            'description': '',
            'category': '',
            'imageUrls': [],
            'specifications': {},
            'stockStatus': '',
        }
        
        try:
            # Product name - try multiple selectors
            name_selectors = [
                'h1.product-title',
                'h1[itemprop="name"]',
                '.product-name h1',
                'h1',
                '.product-title',
            ]
            
            for selector in name_selectors:
                name_elem = soup.select_one(selector)
                if name_elem and name_elem.get_text(strip=True):
                    product['name'] = name_elem.get_text(strip=True)
                    break
            
            # Price extraction
            price_selectors = [
                '.price',
                '.product-price',
                '.price-new',
                '[itemprop="price"]',
                '.current-price',
            ]
            
            for selector in price_selectors:
                price_elem = soup.select_one(selector)
                if price_elem:
                    price_text = price_elem.get_text(strip=True)
                    if '₹' in price_text or 'Rs' in price_text:
                        product['price'] = price_text
                        break
            
            # Original price (if discounted)
            original_price_selectors = [
                '.price-old',
                '.original-price',
                '.was-price',
                '.price .old-price',
            ]
            
            for selector in original_price_selectors:
                orig_elem = soup.select_one(selector)
                if orig_elem:
                    product['originalPrice'] = orig_elem.get_text(strip=True)
                    break
            
            # Description
            desc_selectors = [
                '.product-description',
                '.description',
                '[itemprop="description"]',
                '.product-info .description',
                '#tab-description',
            ]
            
            for selector in desc_selectors:
                desc_elem = soup.select_one(selector)
                if desc_elem:
                    product['description'] = desc_elem.get_text(strip=True)[:1000]  # Limit length
                    break
            
            # Category - try to extract from breadcrumbs or navigation
            breadcrumb_selectors = [
                '.breadcrumb',
                '.breadcrumbs',
                '.navigation-breadcrumb',
            ]
            
            for selector in breadcrumb_selectors:
                breadcrumb = soup.select_one(selector)
                if breadcrumb:
                    links = breadcrumb.select('a')
                    if len(links) >= 2:  # Skip "Home" link
                        product['category'] = links[-2].get_text(strip=True)
                        break
            
            # Images
            image_selectors = [
                '.product-image img',
                '.product-images img',
                '.image-container img',
                'img[itemprop="image"]',
            ]
            
            images = set()
            for selector in image_selectors:
                img_elements = soup.select(selector)
                for img in img_elements:
                    src = img.get('src') or img.get('data-src')
                    if src:
                        full_url = urljoin(url, src)
                        if self.is_valid_image_url(full_url):
                            images.add(full_url)
            
            product['imageUrls'] = list(images)
            
            # Stock status
            stock_selectors = [
                '.stock-status',
                '.availability',
                '.in-stock',
                '.out-of-stock',
            ]
            
            for selector in stock_selectors:
                stock_elem = soup.select_one(selector)
                if stock_elem:
                    stock_text = stock_elem.get_text(strip=True)
                    if any(word in stock_text.lower() for word in ['in stock', 'available', 'in-stock']):
                        product['stockStatus'] = 'In Stock'
                    elif any(word in stock_text.lower() for word in ['out of stock', 'unavailable', 'out-of-stock']):
                        product['stockStatus'] = 'Out of Stock'
                    else:
                        product['stockStatus'] = stock_text
                    break
            
            # Specifications (if available)
            spec_table = soup.select_one('.specifications table, .product-specs table, .spec-table')
            if spec_table:
                specs = {}
                rows = spec_table.select('tr')
                for row in rows:
                    cells = row.select('td, th')
                    if len(cells) >= 2:
                        key = cells[0].get_text(strip=True)
                        value = cells[1].get_text(strip=True)
                        if key and value:
                            specs[key] = value
                product['specifications'] = specs
            
        except Exception as e:
            logger.error(f"Error extracting product data: {e}")
        
        return product

    def scrape_with_selenium(self, url: str) -> Optional[Dict[str, Any]]:
        """Scrape product using Selenium for JavaScript-heavy pages."""
        if not self.driver:
            if not self.setup_driver():
                return None
        
        try:
            self.driver.get(url)
            
            # Wait for page to load
            wait = WebDriverWait(self.driver, 10)
            wait.until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            
            # Get page source and parse with BeautifulSoup
            soup = BeautifulSoup(self.driver.page_source, 'html.parser')
            return self.extract_product_data(soup, url)
            
        except TimeoutException:
            logger.error(f"Timeout loading page: {url}")
            return None
        except Exception as e:
            logger.error(f"Selenium scraping failed for {url}: {e}")
            return None

    def is_valid_image_url(self, url: str) -> bool:
        """Check if URL points to a valid image."""
        image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp']
        url_lower = url.lower()
        return any(url_lower.endswith(ext) for ext in image_extensions)

    def scrape_all_products(self, progress_callback=None):
        """Main scraping method."""
        logger.info("Starting ElectronComponents.com scraping session")
        
        # Get all product URLs
        product_urls = self.get_sitemap_urls()
        
        if not product_urls:
            logger.error("No product URLs found")
            return
        
        logger.info(f"Found {len(product_urls)} products to scrape")
        
        scraped_count = 0
        error_count = 0
        
        for i, url in enumerate(product_urls):
            try:
                # Rate limiting
                if i > 0:
                    delay = self.config.get('delay', 1000) / 1000.0  # Convert ms to seconds
                    time.sleep(delay)
                
                # Scrape product
                product_data = self.scrape_product(url)
                
                if product_data:
                    # Send progress update
                    if progress_callback:
                        progress_callback({
                            'type': 'product_scraped',
                            'product': product_data,
                            'progress': {
                                'current': i + 1,
                                'total': len(product_urls),
                                'scraped': scraped_count + 1,
                                'errors': error_count
                            }
                        })
                    
                    scraped_count += 1
                else:
                    error_count += 1
                
                # Progress logging
                if (i + 1) % 100 == 0:
                    logger.info(f"Progress: {i + 1}/{len(product_urls)} ({scraped_count} scraped, {error_count} errors)")
                
            except KeyboardInterrupt:
                logger.info("Scraping interrupted by user")
                break
            except Exception as e:
                logger.error(f"Unexpected error processing {url}: {e}")
                error_count += 1
        
        logger.info(f"Scraping completed: {scraped_count} products scraped, {error_count} errors")

    def close(self):
        """Cleanup resources."""
        if self.driver:
            self.driver.quit()
        self.session.close()

def main():
    parser = argparse.ArgumentParser(description='ElectronComponents.com Web Scraper')
    parser.add_argument('--config', required=True, help='JSON configuration string')
    args = parser.parse_args()
    
    try:
        config = json.loads(args.config)
        
        def progress_callback(data):
            # Send progress updates to stdout for Node.js to capture
            print(f"PROGRESS:{json.dumps(data)}")
            sys.stdout.flush()
        
        scraper = ElectronComponentsScraper(config)
        scraper.scrape_all_products(progress_callback)
        
    except KeyboardInterrupt:
        logger.info("Scraping interrupted")
    except Exception as e:
        logger.error(f"Scraping failed: {e}")
        sys.exit(1)
    finally:
        if 'scraper' in locals():
            scraper.close()

if __name__ == "__main__":
    main()
