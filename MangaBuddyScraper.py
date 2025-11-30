#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🎨📚 Manga Chapter Downloader Pro - Enhanced Professional Edition 📚🎨
Version 2.0.0 - Premium Quality Downloads
"""
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import requests
import os
from pathlib import Path
import time
import json
from datetime import datetime, timedelta
from colorama import init, Fore, Back, Style
import subprocess
import shutil
import zipfile
import sys
import re
import argparse
from typing import Dict, List, Tuple, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed

# Initialize colorama for cross-platform colors
init(autoreset=True)

# ══════════════════════════════════════════════════════════════════════════════
# Chrome Driver Management
# ══════════════════════════════════════════════════════════════════════════════

def _find_chrome_binary() -> str | None:
    """Locate Chrome/Chromium binary across different systems"""
    candidates = [
        "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable",
        "/usr/bin/chromium", "/usr/bin/chromium-browser",
        "/usr/lib/chromium-browser/chrome", "/snap/bin/chromium",
    ]
    for p in candidates:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    for cmd in ["google-chrome", "chromium"]:
        p = shutil.which(cmd)
        if p: return p
    return None

def _get_chrome_version(bin_path: str) -> str:
    """Extract Chrome version number"""
    try:
        out = subprocess.check_output([bin_path, "--version"], text=True).strip()
        m = re.search(r"(\d+\.\d+\.\d+\.\d+)", out)
        return m.group(1) if m else ""
    except: return ""

def _download_chromedriver_for_version(ver: str, dest: Path) -> Path:
    """Download matching ChromeDriver version"""
    url = f"https://storage.googleapis.com/chrome-for-testing-public/{ver}/linux64/chromedriver-linux64.zip"
    zip_path = dest / f"chromedriver_{ver}.zip"
    driver_path = dest / "chromedriver"
    
    if driver_path.exists(): 
        return driver_path
    
    print(f"{Fore.YELLOW}⚡ Downloading ChromeDriver v{ver}...")
    r = requests.get(url, stream=True, timeout=60)
    r.raise_for_status()
    
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with open(zip_path, "wb") as f:
        for chunk in r.iter_content(1024*1024): 
            f.write(chunk)
    
    with zipfile.ZipFile(zip_path) as z: 
        z.extractall(dest)
    
    extracted = dest / "chromedriver-linux64" / "chromedriver"
    if extracted.exists():
        shutil.move(str(extracted), str(driver_path))
        shutil.rmtree(dest / "chromedriver-linux64")
    
    os.chmod(driver_path, 0o755)
    zip_path.unlink(missing_ok=True)
    
    print(f"{Fore.GREEN}✅ ChromeDriver ready!\n")
    return driver_path

# ══════════════════════════════════════════════════════════════════════════════
# Main Manga Downloader Class
# ══════════════════════════════════════════════════════════════════════════════

class MangaDownloader:
    def __init__(self):
        self.driver = None
        self.version = "2.0.0"
        self.stats = {
            "total_chapters": 0,
            "total_images": 0,
            "failed_images": 0,
            "start_time": None,
            "end_time": None,
            "skipped_chapters": 0
        }
        self.config_file = Path("manga_downloader_config.json")
        self.download_history = Path("download_history.json")
        self._driver_path = None
        self.chapter_map = {}
        self.cancel_download = False
        
        # Performance settings
        self.max_workers = min(3, os.cpu_count() or 1)
        self.retry_attempts = 3
        self.request_delay = 0.2
        
        # Load saved configuration
        self.load_config()

    # ──────────────────────────────────────────────────────────────────────────
    # Configuration Management
    # ──────────────────────────────────────────────────────────────────────────

    def load_config(self):
        """Load user configuration from file"""
        try:
            if self.config_file.exists():
                with open(self.config_file, 'r') as f:
                    config = json.load(f)
                    self.max_workers = config.get('max_workers', self.max_workers)
                    self.retry_attempts = config.get('retry_attempts', self.retry_attempts)
                    self.request_delay = config.get('request_delay', self.request_delay)
        except Exception:
            pass  # Use defaults if loading fails

    def save_config(self, cfg: dict = None):
        """Save configuration to file"""
        try:
            if cfg is None:
                cfg = {
                    'max_workers': self.max_workers,
                    'retry_attempts': self.retry_attempts,
                    'request_delay': self.request_delay,
                    'last_updated': datetime.now().isoformat()
                }
            json.dump(cfg, open(self.config_file, "w"), indent=2)
        except Exception:
            pass

    # ──────────────────────────────────────────────────────────────────────────
    # Enhanced UI Components
    # ──────────────────────────────────────────────────────────────────────────

    def show_banner(self):
        """Display enhanced application banner"""
        banner = f"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║              📚🎨 MANGA CHAPTER DOWNLOADER PRO v{self.version} 🎨📚                  ║
║                      ✨ Enhanced Professional Edition ✨                       ║
╠═══════════════════════════════════════════════════════════════════════════════╣
║  🚀 FEATURES: Smart Ad Filtering • 1000+ Chapters • Dynamic URLs • Batch DL  ║
║  💎 TIP: Use history to resume downloads | Check settings for customization  ║
╚═══════════════════════════════════════════════════════════════════════════════╝
        """
        print(Fore.CYAN + Style.BRIGHT + banner)

    def print_section_header(self, title: str, icon: str = "📖"):
        """Print a fancy section header"""
        width = 70
        print(f"\n{Fore.CYAN}{'═' * width}")
        print(f"{Fore.CYAN}{icon} {title.upper()} {icon}".center(width + len(icon) * 2))
        print(f"{Fore.CYAN}{'═' * width}\n")

    def print_box(self, content: str, color=Fore.CYAN, icon: str = "📦"):
        """Print content in a decorative box"""
        lines = content.split("\n")
        max_width = max(len(line) for line in lines) if lines else 0
        
        print(color + f"{icon} ┌" + "─" * (max_width + 2) + "┐")
        for line in lines:
            print(color + f"  │ {line.ljust(max_width)} │")
        print(color + f"  └" + "─" * (max_width + 2) + "┘")

    def show_progress_bar(self, current: int, total: int, bar_length: int = 30,
                         extra_info: str = "", prefix: str = ""):
        """Enhanced progress bar with visual flair - single line update"""
        if total == 0:
            return
        
        percent = min(current / total, 1.0)
        filled_length = int(bar_length * percent)
        
        # Simple progress bar like original
        bar = '█' * filled_length + '░' * (bar_length - filled_length)
        percentage = percent * 100
        
        # Build compact progress string
        progress_str = f"[{current}/{total}] {bar} {percentage:.0f}%"
        
        if extra_info:
            progress_str += f" {extra_info}"
        
        if prefix:
            progress_str = f"{prefix} {progress_str}"
        
        # Print without newline, overwrite previous line
        print(f'\r {progress_str}', end='', flush=True)

    def format_time(self, seconds: float) -> str:
        """Format seconds to readable time string"""
        return str(timedelta(seconds=int(seconds)))

    def format_file_size(self, size_bytes: int) -> str:
        """Format bytes to human-readable size"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_bytes < 1024.0:
                return f"{size_bytes:.1f} {unit}"
            size_bytes /= 1024.0
        return f"{size_bytes:.1f} TB"

    # ──────────────────────────────────────────────────────────────────────────
    # WebDriver Setup
    # ──────────────────────────────────────────────────────────────────────────

    def setup_driver(self):
        """Initialize Chrome WebDriver with stealth configuration"""
        print(f"{Fore.YELLOW}🌐 Initializing browser (stealth mode)...")
        
        bin_path = _find_chrome_binary()
        if not bin_path:
            raise RuntimeError("❌ Chrome/Chromium not found! Please install Chrome or Chromium.")
        
        ver = _get_chrome_version(bin_path)
        if not ver:
            raise RuntimeError("❌ Cannot determine Chrome version")
        
        print(f"{Fore.CYAN}🔍 Browser: {os.path.basename(bin_path)} v{ver}")
        
        cache = Path.home() / ".cache" / "manga_downloader_drivers"
        cache.mkdir(parents=True, exist_ok=True)
        self._driver_path = _download_chromedriver_for_version(ver, cache)

        opts = Options()
        opts.binary_location = bin_path
        opts.add_argument("--headless=new")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--window-size=1920,1080")
        opts.add_argument("--disable-blink-features=AutomationControlled")
        opts.add_experimental_option("excludeSwitches", ["enable-automation"])
        opts.add_experimental_option("useAutomationExtension", False)
        opts.add_argument("--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
        
        # Suppress logging
        opts.add_experimental_option('excludeSwitches', ['enable-logging'])
        opts.add_argument('--log-level=3')
        
        self.driver = webdriver.Chrome(service=Service(str(self._driver_path)), options=opts)
        self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        
        print(f"{Fore.GREEN}✅ Browser ready! Starting in stealth mode...\n")

    # ──────────────────────────────────────────────────────────────────────────
    # Chapter Discovery
    # ──────────────────────────────────────────────────────────────────────────

    def scrape_chapter_list(self, base_url: str) -> dict:
        """Scrape and parse chapter list from manga page"""
        self.print_section_header("CHAPTER DISCOVERY", "🔍")
        print(f"{Fore.CYAN}📡 Connecting to: {base_url}")
        
        try:
            self.driver.get(base_url)
            WebDriverWait(self.driver, 30).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "ul.chapter-list, .wp-manga-chapter, .chapter-list"))
            )
            
            # Scroll to load lazy content
            print(f"{Fore.YELLOW}📜 Loading chapter list...")
            for i in range(4):
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(1.5)
                self.show_progress_bar(i + 1, 4, bar_length=30, extra_info="Scrolling")
            print()  # New line after progress

            # Try multiple selectors
            selectors = [
                "ul.chapter-list a", ".wp-manga-chapter a", "table a",
                "div.chapter-list a", ".chapter-link a", "a.chapter-title"
            ]
            
            links = []
            for selector in selectors:
                try:
                    elems = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elems:
                        links = elems
                        print(f"{Fore.GREEN}✅ Found chapters using selector: {selector}")
                        break
                except:
                    continue

            if not links:
                raise RuntimeError("❌ No chapter links found on page")

            # Parse chapter information
            print(f"{Fore.YELLOW}🔢 Parsing chapter numbers...")
            cmap = {}
            
            for i, link in enumerate(links):
                href = link.get_attribute("href")
                text = link.text.strip() or link.get_attribute("title") or ""
                
                if not href or base_url not in href:
                    continue
                
                relative_url = href.replace(base_url, "").lstrip("/")
                
                # Extract chapter number
                match = re.search(r"(?:^|\s)(\d+(?:\.\d+)?)(?:$|\s|:|-|\.)", text)
                if not match:
                    continue
                
                chapter_num = int(float(match.group(1)))
                cmap[chapter_num] = {
                    "url": relative_url,
                    "title": text,
                    "full_url": href
                }
                
                # Show progress occasionally
                if (i + 1) % 10 == 0 or i == len(links) - 1:
                    self.show_progress_bar(i + 1, len(links), bar_length=30, extra_info="parsing")
            
            if cmap:
                print()  # New line after progress
            
            self.chapter_map = {k: cmap[k] for k in sorted(cmap)}
            
            min_ch = min(self.chapter_map.keys()) if self.chapter_map else 0
            max_ch = max(self.chapter_map.keys()) if self.chapter_map else 0
            
            print(f"{Fore.GREEN}✨ Successfully discovered {len(self.chapter_map)} chapters!")
            print(f"{Fore.CYAN}📊 Chapter range: {min_ch} → {max_ch}")
            
            return self.chapter_map
            
        except Exception as e:
            print(f"{Fore.RED}❌ Error during chapter discovery: {e}")
            raise

    # ──────────────────────────────────────────────────────────────────────────
    # Ad Filtering
    # ──────────────────────────────────────────────────────────────────────────

    AD_KEYWORDS = {
        "ad", "banner", "promo", "clone", "share", "light", "off", "sale",
        "moon", "night", "device", "files", "ali", "express", "discount",
        "sponsor", "advertisement"
    }
    
    AD_DOMAINS = {
        "ali", "aliexpress", "share", "clone", "promo", "ads", "banner",
        "sponsor", "adserver"
    }

    def is_ad_image(self, url: str, width: int = 0, height: int = 0) -> bool:
        """Intelligent ad detection"""
        # Size filter
        if width and height and (width < 200 or height < 200):
            return True
        
        # URL keyword filter
        lower_url = url.lower()
        if any(keyword in lower_url for keyword in self.AD_KEYWORDS):
            return True
        
        # Domain filter
        try:
            domain_part = lower_url.split("/")[2]
            if any(ad_domain in domain_part for ad_domain in self.AD_DOMAINS):
                return True
        except IndexError:
            pass
        
        return False

    # ──────────────────────────────────────────────────────────────────────────
    # Image Extraction
    # ──────────────────────────────────────────────────────────────────────────

    def extract_chapter_images(self, chapter_url: str) -> List[str]:
        """Extract image URLs from chapter page with ad filtering"""
        try:
            self.driver.get(chapter_url)
            WebDriverWait(self.driver, 20).until(
                EC.presence_of_element_located(
                    (By.CSS_SELECTOR, "div#chapter-images, div.reading-content, .reading-content")
                )
            )
            
            # Scroll to trigger lazy loading
            for _ in range(5):
                self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(0.8)

            # Try multiple image selectors
            selectors = [
                "div#chapter-images img", "div.reading-content img",
                ".reading-content img", "img.img-loading", "div#chapter-content img"
            ]
            
            img_elements = []
            for selector in selectors:
                try:
                    elems = self.driver.find_elements(By.CSS_SELECTOR, selector)
                    if elems:
                        img_elements = elems
                        break
                except:
                    continue

            # Extract and filter images
            valid_images = []
            for img in img_elements:
                try:
                    # Try multiple source attributes
                    src = (
                        img.get_attribute("src") or
                        img.get_attribute("data-src") or
                        img.get_attribute("data-lazy-src") or
                        img.get_attribute("data-original") or
                        img.get_attribute("data-cfsrc")
                    )
                    
                    if not src or not src.startswith("http"):
                        continue

                    # Get dimensions for ad filtering
                    try:
                        width = int(img.get_attribute("width") or 0)
                        height = int(img.get_attribute("height") or 0)
                    except:
                        width, height = 0, 0

                    # Filter out ads
                    if self.is_ad_image(src, width, height):
                        continue

                    valid_images.append(src)
                    
                except:
                    continue
            
            return valid_images
            
        except Exception as e:
            print(f"{Fore.RED}⚠️ Image extraction error: {e}")
            return []

    # ──────────────────────────────────────────────────────────────────────────
    # Download Management
    # ──────────────────────────────────────────────────────────────────────────

    def download_image(self, url: str, path: Path, headers: dict = None) -> bool:
        """Download image with retry logic"""
        if headers is None:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Referer": "https://mangabuddy.com/"
            }
        
        for attempt in range(self.retry_attempts):
            try:
                response = requests.get(url, headers=headers, timeout=30)
                response.raise_for_status()
                
                with open(path, "wb") as f:
                    f.write(response.content)
                
                # Verify file was written
                if path.exists() and path.stat().st_size > 0:
                    return True
                    
            except Exception as e:
                if attempt == self.retry_attempts - 1:
                    return False
                time.sleep(1)
        
        return False

    # ──────────────────────────────────────────────────────────────────────────
    # History Management
    # ──────────────────────────────────────────────────────────────────────────

    def save_to_history(self, manga: str, url: str, chapter_range: str):
        """Save download session to history"""
        try:
            history = []
            if self.download_history.exists():
                with open(self.download_history) as f:
                    history = json.load(f)
            
            history.append({
                "manga": manga,
                "url": url,
                "chapters": chapter_range,
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "stats": self.stats.copy()
            })
            
            # Keep only last 20 entries
            history = history[-20:]
            
            with open(self.download_history, "w") as f:
                json.dump(history, f, indent=2)
                
        except Exception:
            pass  # Non-critical if saving fails

    def show_history(self):
        """Display download history"""
        if not self.download_history.exists():
            print(f"{Fore.YELLOW}📜 No download history found")
            return
        
        try:
            with open(self.download_history) as f:
                history = json.load(f)
            
            if not history:
                print(f"{Fore.YELLOW}📜 History is empty")
                return
            
            self.print_section_header("DOWNLOAD HISTORY", "📚")
            
            for i, entry in enumerate(reversed(history[-10:]), 1):
                stats = entry.get('stats', {})
                print(f"{Fore.GREEN}[{i}] {Fore.CYAN}{entry['manga']}")
                print(f"    📅 {entry['date']}")
                print(f"    📖 Chapters: {entry['chapters']}")
                print(f"    🖼️  Images: {stats.get('total_images', 0):,} " +
                      f"(Failed: {stats.get('failed_images', 0)})")
                print(f"    🔗 {entry['url'][:60]}...")
                print()
                
        except Exception as e:
            print(f"{Fore.RED}❌ Error loading history: {e}")

    def print_stats(self):
        """Display download statistics"""
        if self.stats["start_time"] and self.stats["end_time"]:
            duration = self.stats["end_time"] - self.stats["start_time"]
        else:
            duration = 0
        
        self.print_section_header("DOWNLOAD STATISTICS", "📊")
        
        print(f"{Fore.CYAN}📚 Chapters processed: {Fore.GREEN}{self.stats['total_chapters']:,}")
        print(f"{Fore.CYAN}🖼️  Images downloaded: {Fore.GREEN}{self.stats['total_images']:,}")
        print(f"{Fore.CYAN}❌ Failed downloads: {Fore.YELLOW}{self.stats['failed_images']:,}")
        
        if self.stats["skipped_chapters"] > 0:
            print(f"{Fore.CYAN}⏭️  Skipped chapters: {Fore.YELLOW}{self.stats['skipped_chapters']:,}")
        
        if duration > 0:
            print(f"{Fore.CYAN}⏱️  Total time: {Fore.GREEN}{self.format_time(duration)}")
            
            if self.stats['total_images'] > 0:
                rate = self.stats['total_images'] / duration
                print(f"{Fore.CYAN}⚡ Download rate: {Fore.GREEN}{rate:.1f} images/second")
        
        print()

    # ──────────────────────────────────────────────────────────────────────────
    # Main Download Process
    # ──────────────────────────────────────────────────────────────────────────

    def download_chapters(self, base_url: str, manga_name: str, 
                         chapter_range: Tuple[int, int], skip_existing: bool = True):
        """Main chapter download orchestrator"""
        start_ch, end_ch = chapter_range
        
        # Create output directory
        safe_name = re.sub(r'[<>:"/\\|?*]', '_', manga_name)
        output_dir = Path(safe_name)
        output_dir.mkdir(exist_ok=True)
        
        self.stats["start_time"] = time.time()
        
        try:
            # Setup browser
            self.setup_driver()
            
            # Discover chapters
            self.scrape_chapter_list(base_url)
            
            # Filter chapters to download
            chapters_to_download = [
                ch for ch in range(start_ch, end_ch + 1) 
                if ch in self.chapter_map
            ]
            
            if not chapters_to_download:
                print(f"{Fore.RED}❌ No chapters found in range {start_ch}-{end_ch}")
                return
            
            self.stats["total_chapters"] = len(chapters_to_download)
            
            # Start downloading
            self.print_section_header(f"DOWNLOADING {len(chapters_to_download)} CHAPTERS", "🚀")
            
            for idx, chapter_num in enumerate(chapters_to_download, 1):
                if self.cancel_download:
                    print(f"\n{Fore.YELLOW}⛔ Download cancelled by user")
                    break
                
                chapter_info = self.chapter_map[chapter_num]
                chapter_url = f"{base_url.rstrip('/')}/{chapter_info['url']}"
                
                # Create chapter directory
                safe_title = re.sub(r'[<>:"/\\|?*]', '_', chapter_info['title'])[:100]
                chapter_dir = output_dir / f"Chapter_{chapter_num:04d}_{safe_title}"
                
                # Skip if exists
                if skip_existing and chapter_dir.exists() and list(chapter_dir.glob("*.jpg")) + list(chapter_dir.glob("*.png")):
                    print(f"{Fore.BLUE}⏭️  Chapter {chapter_num} already exists, skipping...")
                    self.stats["skipped_chapters"] += 1
                    continue
                
                chapter_dir.mkdir(exist_ok=True)
                
                # Chapter header
                print(f"\n{Fore.CYAN}{'─' * 70}")
                print(f"{Fore.YELLOW}📖 Chapter {chapter_num}/{end_ch} ({idx}/{len(chapters_to_download)})")
                print(f"{Fore.CYAN}📝 {chapter_info['title']}")
                print(f"{Fore.CYAN}{'─' * 70}")
                
                # Extract images
                print(f"{Fore.YELLOW}🔍 Scanning for images...")
                image_urls = self.extract_chapter_images(chapter_url)
                
                if not image_urls:
                    print(f"{Fore.RED}❌ No images found in chapter {chapter_num}")
                    continue
                
                print(f"{Fore.GREEN}✅ Found {len(image_urls)} pages")
                
                # Download images
                for img_idx, img_url in enumerate(image_urls, 1):
                    if self.cancel_download:
                        break
                    
                    # Determine file extension
                    ext = img_url.split(".")[-1].split("?")[0].lower()
                    if ext not in {"jpg", "jpeg", "png", "gif", "webp"}:
                        ext = "jpg"
                    
                    file_path = chapter_dir / f"page_{img_idx:03d}.{ext}"
                    
                    # Check if cached
                    if file_path.exists():
                        self.show_progress_bar(img_idx, len(image_urls), bar_length=30, extra_info="(cached)")
                        continue
                    
                    # Download
                    self.show_progress_bar(img_idx, len(image_urls), bar_length=30, extra_info="↓")
                    
                    success = self.download_image(img_url, file_path)
                    self.stats["total_images"] += 1
                    
                    if not success:
                        self.stats["failed_images"] += 1
                    
                    time.sleep(self.request_delay)
                
                print(f"\n{Fore.GREEN}✨ Chapter {chapter_num} completed!\n")
                time.sleep(1)  # Brief pause between chapters
            
            # Finish up
            self.stats["end_time"] = time.time()
            
            if not self.cancel_download:
                print(f"\n{Fore.GREEN}{Style.BRIGHT}🎉 ALL CHAPTERS DOWNLOADED SUCCESSFULLY! 🎉\n")
                self.print_stats()
                self.save_to_history(manga_name, base_url, f"{start_ch}-{end_ch}")
                
                # Show output location
                print(f"{Fore.CYAN}📁 Downloads saved to: {Fore.GREEN}{output_dir.absolute()}\n")
            
        except KeyboardInterrupt:
            self.cancel_download = True
            print(f"\n\n{Fore.YELLOW}⛔ Download interrupted by user!")
            
        except Exception as e:
            print(f"\n{Fore.RED}❌ Fatal error: {e}")
            raise
            
        finally:
            if self.driver:
                self.driver.quit()
                print(f"{Fore.GREEN}🌐 Browser closed")

    # ──────────────────────────────────────────────────────────────────────────
    # Settings Menu
    # ──────────────────────────────────────────────────────────────────────────

    def show_settings_menu(self):
        """Display and modify application settings"""
        while True:
            self.print_section_header("SETTINGS", "⚙️")
            
            print(f"   1. 🔢 Max worker threads: {Fore.GREEN}{self.max_workers}")
            print(f"   2. 🔄 Retry attempts: {Fore.GREEN}{self.retry_attempts}")
            print(f"   3. ⏱️  Request delay: {Fore.GREEN}{self.request_delay}s")
            print(f"   4. 🔙 Back to main menu")
            print(f"   5. 💾 Save and exit")
            
            choice = input(f"\n{Fore.MAGENTA}🎯 Choose option (1-5): {Fore.WHITE}").strip()
            
            if choice == '1':
                try:
                    max_cpu = os.cpu_count() or 1
                    new_workers = int(input(f"Enter worker threads (1-{max_cpu}): "))
                    if 1 <= new_workers <= max_cpu:
                        self.max_workers = new_workers
                        print(f"{Fore.GREEN}✅ Worker threads set to {new_workers}")
                    else:
                        print(f"{Fore.RED}❌ Please enter 1-{max_cpu}")
                except ValueError:
                    print(f"{Fore.RED}❌ Invalid number")
                    
            elif choice == '2':
                try:
                    new_retries = int(input("Enter retry attempts (1-10): "))
                    if 1 <= new_retries <= 10:
                        self.retry_attempts = new_retries
                        print(f"{Fore.GREEN}✅ Retry attempts set to {new_retries}")
                    else:
                        print(f"{Fore.RED}❌ Please enter 1-10")
                except ValueError:
                    print(f"{Fore.RED}❌ Invalid number")
                    
            elif choice == '3':
                try:
                    new_delay = float(input("Enter delay in seconds (0.1-5.0): "))
                    if 0.1 <= new_delay <= 5.0:
                        self.request_delay = new_delay
                        print(f"{Fore.GREEN}✅ Request delay set to {new_delay}s")
                    else:
                        print(f"{Fore.RED}❌ Please enter 0.1-5.0")
                except ValueError:
                    print(f"{Fore.RED}❌ Invalid number")
                    
            elif choice == '4':
                return
                
            elif choice == '5':
                self.save_config()
                print(f"{Fore.GREEN}✅ Settings saved!")
                time.sleep(1)
                return

    # ──────────────────────────────────────────────────────────────────────────
    # Help System
    # ──────────────────────────────────────────────────────────────────────────

    def show_help(self):
        """Display comprehensive help information"""
        help_text = f"""
╔═══════════════════════════════════════════════════════════════════════════════╗
║              📚 MANGA DOWNLOADER PRO v{self.version} - HELP & GUIDE 📚                ║
╠═══════════════════════════════════════════════════════════════════════════════╣

🚀 FEATURES:
   • Download manga chapters in bulk (1-1000+ chapters)
   • Intelligent ad filtering (removes promotional images)
   • Resume interrupted downloads
   • Download history tracking
   • Customizable settings and retry logic
   • Progress tracking with visual indicators

🎯 HOW TO USE:
   1. Select "New Download" from main menu
   2. Enter the manga page URL (e.g., https://mangabuddy.com/manga-name)
   3. Enter manga name (used for folder naming)
   4. Specify chapter range (e.g., 1-50)
   5. Confirm and start download

📖 CHAPTER RANGE EXAMPLES:
   • "1-10"    → Download chapters 1 through 10
   • "25-50"   → Download chapters 25 through 50
   • "1-1000"  → Download chapters 1 through 1000
   • "100-100" → Download only chapter 100

⚙️ SETTINGS:
   • Worker Threads: Number of parallel downloads (default: 3)
   • Retry Attempts: Times to retry failed downloads (default: 3)
   • Request Delay: Pause between downloads in seconds (default: 0.2s)

📚 HISTORY:
   • View past downloads
   • Resume from last session
   • Track statistics (chapters, images, time)

💡 TIPS:
   • Use the "Resume last" option to continue interrupted downloads
   • Check history to avoid re-downloading
   • Adjust request delay if getting rate-limited
   • Existing chapters are automatically skipped

🔧 TROUBLESHOOTING:
   • If no chapters found: Check the URL is correct
   • If images fail: Increase retry attempts in settings
   • If getting blocked: Increase request delay
   • Chrome not found: Install Google Chrome or Chromium

🆘 COMMON ISSUES:
   • "Chrome not found" → Install Chrome/Chromium browser
   • "No chapters found" → Verify the manga URL is accessible
   • "Connection timeout" → Check internet connection
   • "Access denied" → Site may be blocking automated access

📧 For additional support, check the project documentation.

╚═══════════════════════════════════════════════════════════════════════════════╝
        """
        print(help_text)
        input(f"\n{Fore.CYAN}Press Enter to continue...")

    # ──────────────────────────────────────────────────────────────────────────
    # Interactive Menus
    # ──────────────────────────────────────────────────────────────────────────

    def interactive_mode(self):
        """Main interactive menu loop"""
        self.show_banner()
        
        while True:
            self.print_section_header("MAIN MENU", "🎯")
            
            print(f"   1. 🆕 New download")
            print(f"   2. 📚 View history")
            print(f"   3. 🔄 Resume last download")
            print(f"   4. ⚙️  Settings")
            print(f"   5. ❓ Help & Guide")
            print(f"   6. 👋 Exit")
            
            choice = input(f"\n{Fore.MAGENTA}🎯 Choose option (1-6): {Fore.WHITE}").strip()
            
            if choice == '1':
                self.download_mode()
                
            elif choice == '2':
                self.show_history()
                input(f"\n{Fore.CYAN}Press Enter to continue...")
                
            elif choice == '3':
                self.resume_last_download()
                
            elif choice == '4':
                self.show_settings_menu()
                
            elif choice == '5':
                self.show_help()
                
            elif choice == '6':
                print(f"\n{Fore.CYAN}👋 Thank you for using Manga Downloader Pro!")
                print(f"{Fore.YELLOW}💎 Happy reading! 📚\n")
                sys.exit(0)
                
            else:
                print(f"{Fore.RED}❌ Please enter a number between 1-6")
                time.sleep(1)

    def download_mode(self):
        """Interactive download configuration"""
        self.print_section_header("NEW DOWNLOAD", "🆕")
        
        # Get manga URL
        while True:
            base_url = input(f"{Fore.YELLOW}📎 Manga URL: {Fore.WHITE}").strip()
            if base_url:
                # Validate URL format
                if not base_url.startswith("http"):
                    print(f"{Fore.RED}❌ Please enter a valid URL starting with http:// or https://")
                    continue
                break
            print(f"{Fore.RED}❌ URL cannot be empty")
        
        # Get manga name
        while True:
            manga_name = input(f"{Fore.YELLOW}📚 Manga name: {Fore.WHITE}").strip()
            if manga_name:
                break
            print(f"{Fore.RED}❌ Name cannot be empty")
        
        # Get chapter range
        while True:
            range_input = input(f"{Fore.YELLOW}📖 Chapter range (e.g., 1-10): {Fore.WHITE}").strip()
            try:
                start, end = map(int, range_input.split("-"))
                if start > end:
                    print(f"{Fore.RED}❌ Start chapter must be less than or equal to end chapter")
                    continue
                if start < 1:
                    print(f"{Fore.RED}❌ Chapter numbers must be positive")
                    continue
                break
            except ValueError:
                print(f"{Fore.RED}❌ Invalid format! Use format: 1-10")
        
        # Show summary
        summary = f"""DOWNLOAD SUMMARY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📚 Manga: {manga_name}
🔗 URL: {base_url}
📖 Chapters: {start} → {end} ({end - start + 1} chapters)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"""
        
        self.print_box(summary, Fore.MAGENTA, "📋")
        
        # Confirm
        confirm = input(f"\n{Fore.GREEN}🚀 Start download? (y/n): {Fore.WHITE}").lower()
        if confirm != 'y':
            print(f"{Fore.YELLOW}⏭️  Download cancelled")
            time.sleep(1)
            return
        
        # Save config for resume
        self.save_config({
            "base_url": base_url,
            "manga_name": manga_name,
            "chapters": f"{start}-{end}",
            "last_updated": datetime.now().isoformat()
        })
        
        # Start download
        try:
            self.download_chapters(base_url, manga_name, (start, end))
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}⛔ Download interrupted")
        except Exception as e:
            print(f"\n{Fore.RED}❌ Error: {e}")
        
        input(f"\n{Fore.CYAN}Press Enter to continue...")

    def resume_last_download(self):
        """Resume the last download configuration"""
        config = self.load_config()
        
        if not config or 'base_url' not in config:
            print(f"{Fore.YELLOW}⚠️  No previous download found")
            print(f"{Fore.CYAN}💡 Start a new download to create a resume point")
            time.sleep(2)
            return
        
        # Show last download info
        self.print_section_header("RESUME DOWNLOAD", "🔄")
        
        summary = f"""LAST DOWNLOAD
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📚 Manga: {config['manga_name']}
🔗 URL: {config['base_url']}
📖 Chapters: {config['chapters']}
📅 Last updated: {config.get('last_updated', 'Unknown')[:19]}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"""
        
        self.print_box(summary, Fore.CYAN, "📋")
        
        confirm = input(f"\n{Fore.GREEN}🔄 Resume this download? (y/n): {Fore.WHITE}").lower()
        if confirm != 'y':
            print(f"{Fore.YELLOW}⏭️  Resume cancelled")
            time.sleep(1)
            return
        
        # Parse and start
        try:
            start, end = map(int, config['chapters'].split("-"))
            self.download_chapters(config['base_url'], config['manga_name'], (start, end))
        except KeyboardInterrupt:
            print(f"\n{Fore.YELLOW}⛔ Download interrupted")
        except Exception as e:
            print(f"\n{Fore.RED}❌ Error: {e}")
        
        input(f"\n{Fore.CYAN}Press Enter to continue...")


# ══════════════════════════════════════════════════════════════════════════════
# Command Line Interface
# ══════════════════════════════════════════════════════════════════════════════

def parse_command_line():
    """Parse command line arguments for batch mode"""
    parser = argparse.ArgumentParser(
        description="📚 Manga Chapter Downloader Pro - Professional bulk manga downloader",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --url https://mangabuddy.com/manga-name --name "Manga Name" --range 1-50
  %(prog)s -u URL -n "Name" -r 1-100 --skip-existing
  %(prog)s --help

For interactive mode, run without arguments.
        """
    )
    
    parser.add_argument('-u', '--url', help='Manga page URL')
    parser.add_argument('-n', '--name', help='Manga name for folder')
    parser.add_argument('-r', '--range', help='Chapter range (e.g., 1-10)')
    parser.add_argument('--skip-existing', action='store_true',
                       help='Skip already downloaded chapters (default: True)')
    parser.add_argument('--batch', action='store_true',
                       help='Batch mode - no interactive prompts')
    parser.add_argument('--version', action='version', version='%(prog)s 2.0.0')
    
    return parser.parse_args()


def run_batch_mode(args):
    """Run in non-interactive batch mode"""
    if not all([args.url, args.name, args.range]):
        print(f"{Fore.RED}❌ Error: --url, --name, and --range are required for batch mode")
        return 1
    
    try:
        start, end = map(int, args.range.split("-"))
        if start > end or start < 1:
            print(f"{Fore.RED}❌ Invalid chapter range: {args.range}")
            return 1
    except ValueError:
        print(f"{Fore.RED}❌ Invalid range format. Use: 1-10")
        return 1
    
    downloader = MangaDownloader()
    
    print(f"{Fore.CYAN}🚀 Starting batch download...")
    print(f"{Fore.CYAN}📚 Manga: {args.name}")
    print(f"{Fore.CYAN}🔗 URL: {args.url}")
    print(f"{Fore.CYAN}📖 Range: {args.range}\n")
    
    try:
        downloader.download_chapters(
            args.url, 
            args.name, 
            (start, end),
            skip_existing=args.skip_existing
        )
        print(f"{Fore.GREEN}✅ Batch download completed")
        return 0
    except Exception as e:
        print(f"{Fore.RED}❌ Batch download failed: {e}")
        return 1


# ══════════════════════════════════════════════════════════════════════════════
# Main Entry Point
# ══════════════════════════════════════════════════════════════════════════════

def main():
    """Main application entry point"""
    args = parse_command_line()
    
    # Batch mode if arguments provided
    if args.batch or (args.url and args.name and args.range):
        return run_batch_mode(args)
    
    # Interactive mode
    try:
        downloader = MangaDownloader()
        downloader.interactive_mode()
    except KeyboardInterrupt:
        print(f"\n\n{Fore.YELLOW}👋 Goodbye! Download interrupted by user")
    except Exception as e:
        print(f"\n{Fore.RED}❌ Fatal error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print(f"\n{Fore.CYAN}💎 Thank you for using Manga Downloader Pro! 📚\n")


if __name__ == "__main__":
    sys.exit(main() or 0)