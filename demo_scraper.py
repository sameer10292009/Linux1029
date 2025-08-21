#!/usr/bin/env python3
"""
Demo ElectronComponents.com Web Scraper
Simple implementation for demonstration purposes
"""

import sys
import json
import time
import random
import argparse
from datetime import datetime
from typing import Dict, List, Any

def log_info(message: str):
    """Log info message to stdout for Node.js to capture"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"INFO: {timestamp} - {message}", flush=True)

def log_error(message: str):
    """Log error message to stderr for Node.js to capture"""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"ERROR: {timestamp} - {message}", file=sys.stderr, flush=True)

def emit_progress(data: Dict[str, Any]):
    """Emit progress data as JSON for Node.js to parse"""
    print(f"PROGRESS:{json.dumps(data)}", flush=True)

def generate_demo_product(index: int) -> Dict[str, Any]:
    """Generate demo electronic component product"""
    categories = ["Resistors", "Capacitors", "Semiconductors", "Integrated Circuits", "Connectors"]
    manufacturers = ["Texas Instruments", "Microchip", "Analog Devices", "NXP", "STMicroelectronics"]
    
    category = random.choice(categories)
    manufacturer = random.choice(manufacturers)
    
    return {
        "name": f"{manufacturer} {category[:-1]} {random.randint(100, 9999)}",
        "url": f"https://www.electroncomponents.com/product/{index}",
        "price": f"${random.uniform(0.10, 99.99):.2f}",
        "currency": "USD",
        "description": f"High-quality {category.lower()[:-1]} from {manufacturer}. Suitable for various electronic applications.",
        "imageUrls": [f"https://www.electroncomponents.com/images/product_{index}.jpg"],
        "category": category,
        "manufacturer": manufacturer,
        "stockStatus": random.choice(["In Stock", "Limited Stock", "Out of Stock"]),
        "specifications": {
            "part_number": f"EC-{random.randint(10000, 99999)}",
            "package": random.choice(["DIP-8", "SMD", "TO-220", "SOT-23"]),
            "voltage": f"{random.randint(3, 24)}V",
            "current": f"{random.randint(10, 1000)}mA"
        },
        "scrapedAt": datetime.now().isoformat(),
        "sessionId": None  # Will be set by scraper manager
    }

def main():
    parser = argparse.ArgumentParser(description="Demo ElectronComponents.com Web Scraper")
    parser.add_argument("--config", required=True, help="JSON configuration string")
    args = parser.parse_args()

    try:
        config = json.loads(args.config)
        log_info(f"Starting demo scraping with config: {config}")
        
        max_pages = min(config.get("maxPages", 100), 1000)  # Limit to 1000 for demo
        request_delay = max(config.get("requestDelay", 2000) / 1000, 1.0)  # Convert ms to seconds, min 1s
        
        log_info(f"Demo scraper will generate {max_pages} sample products with {request_delay}s delay")
        
        for i in range(1, max_pages + 1):
            # Generate demo product
            product = generate_demo_product(i)
            
            # Emit progress with product data
            progress_data = {
                "type": "product_scraped",
                "product": product,
                "progress": {
                    "scraped": i,
                    "total": max_pages,
                    "errors": 0,
                    "percentage": round((i / max_pages) * 100, 1)
                }
            }
            
            emit_progress(progress_data)
            log_info(f"Scraped product {i}/{max_pages}: {product['name']} - {product['price']}")
            
            # Respect delay
            time.sleep(request_delay)
            
            # Simulate occasional errors for realism
            if random.random() < 0.02:  # 2% chance of error
                log_error(f"Simulated error processing product {i}")
        
        log_info(f"Demo scraping completed successfully! Generated {max_pages} products")
        sys.exit(0)
        
    except KeyboardInterrupt:
        log_info("Demo scraping interrupted by user")
        sys.exit(1)
    except Exception as e:
        log_error(f"Demo scraper failed: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()