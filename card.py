import requests
import json
import time
import random
import re
import logging
from typing import Dict, Optional, List
import sys

# --- Logging ---
logging.basicConfig(
    format='%(asctime)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# --- Dolphin ASCII Art (Replaced) ---
DOLPHIN_ART = r"""
                                  __
                               _.-~  )
                    _..--~~~~,'   ,-/     _
                 .-'. . . .'   ,-','    ,' )
               ,'. . . _   ,--~,-'__..-'  ,'
             ,'. . .  (@)' ---~~~~      ,'
            /. . . . '~~             ,-'
           /. . . . .             ,-'
          ; . . . .  - .        ,'
         : . . . .       _     /
        . . . . .          `-.:
       . . . ./  - .          )
      .  . . |  _____..---.._/ ____ DOLPHIN _
~---~~~~----~~~~             ~~
"""

#
# --- (CLASSES: TempMailClient and AquaBTCApiClient) ---
# (These classes are identical to your original code.)
#

class TempMailClient:
    def __init__(self):
        self.base_url = "https://api.internal.temp-mail.io/api/v3"
        self.email = None
        self.token = None
        
    def generate_email(self) -> Optional[str]:
        """Generate a temporary email address"""
        try:
            url = f"{self.base_url}/email/new"
            data = json.dumps({
                "min_name_length": 10,
                "max_name_length": 10
            }).encode("utf-8")

            headers = {
                "Content-Type": "application/json",
                "accept": "application/json",
                "User-Agent": "Mozilla/5.0"
            }

            response = requests.post(url, data=data, headers=headers, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                self.email = data.get("email")
                self.token = data.get("token")
                logger.info(f"Temporary email created: {self.email}")
                return self.email
            else:
                logger.error(f"Failed to create temp email: {response.status_code}")
                return None
                
        except Exception as e:
            logger.error(f"Error creating temp email: {e}")
            return None
    
    def get_inbox(self) -> List[Dict]:
        """Get all messages from inbox"""
        if not self.email:
            return []
            
        try:
            url = f"{self.base_url}/email/{self.email}/messages"
            headers = {
                "accept": "application/json",
                "User-Agent": "Mozilla/5.0"
            }
            
            response = requests.get(url, headers=headers, timeout=30)
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Failed to get inbox: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error getting inbox: {e}")
            return []
    
    def wait_for_otp(self, timeout: int = 120) -> Optional[str]:
        """Wait for OTP email and extract the code"""
        logger.info(f"Waiting for OTP email... (timeout: {timeout}s)")
        
        start_time = time.time()
        while time.time() - start_time < timeout:
            messages = self.get_inbox()
            
            for message in messages:
                subject = message.get("subject", "").lower()
                body_text = message.get("body_text", "")
                
                # Check if this is an OTP email
                if any(keyword in subject for keyword in ['otp', 'verification', 'code', 'aquabtc']):
                    otp = self.extract_otp_from_email(body_text)
                    if otp:
                        logger.info(f"OTP email found! Code: {otp}")
                        return otp
            
            # Wait before checking again
            time.sleep(5)
            logger.info("Checking for OTP emails...")
        
        logger.error("OTP timeout - no OTP received")
        return None
    
    def extract_otp_from_email(self, email_body: str) -> Optional[str]:
        """Extract OTP code from email body"""
        patterns = [
            r'\b\d{6}\b',  # 6-digit OTP
            r'code[\s:is]*[>]?[\s:]*[>]?[\s:]*(\d{6})',
            r'OTP[\s:is]*[>]?[\s:]*[>]?[\s:]*(\d{6})',
            r'verification[\s:is]*[>]?[\s:]*[>]?[\s:]*(\d{6})',
            r'(\d{4,8})',  # Any 4-8 digit number
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, email_body, re.IGNORECASE)
            if matches:
                for match in matches:
                    if isinstance(match, tuple):
                        match = match[0]
                    if match.isdigit() and 4 <= len(match) <= 8:
                        return match
        
        six_digit_matches = re.findall(r'\b\d{6}\b', email_body)
        if six_digit_matches:
            return six_digit_matches[0]
            
        return None

class AquaBTCApiClient:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
        self.access_token = None
        self.refresh_token = None
        self.temp_mail = TempMailClient()
        
        self.session.headers.update({
            'user-agent': 'Dart/3.4 (dart:io)',
            'accept-encoding': 'gzip',
            'Content-Type': 'application/json'
        })
    
    def check_service_status(self) -> bool:
        try:
            if not self.base_url:
                logger.error("API URL is not set.")
                return False
            response = self.session.get(f"{self.base_url}/marketplace/tiles/?build=208&region=BD")
            if response.status_code == 200:
                tiles = response.json()
                dolphin_active = any(tile['name'] == 'dolphin_card' and tile['is_active'] for tile in tiles)
                logger.info(f"Card service active: {dolphin_active}")
                return dolphin_active
            logger.error(f"Service status check failed: {response.status_code}")
            return False
        except Exception as e:
            logger.error(f"Error checking service status (is API URL correct?): {e}")
            return False
    
    def login_request(self, email: str) -> bool:
        try:
            payload = {"email": email, "language": "en"}
            response = self.session.post(f"{self.base_url}/auth/login/", json=payload)
            if response.status_code == 200:
                logger.info("Login OTP requested successfully")
                return True
            else:
                logger.error(f"Login request failed: {response.status_code} - {response.text}")
                return False
        except Exception as e:
            logger.error(f"Error during login request: {e}")
            return False
    
    def verify_otp(self, email: str, otp_code: str) -> bool:
        try:
            payload = {"email": email, "otp_code": otp_code}
            response = self.session.post(f"{self.base_url}/auth/verify/", json=payload)
            if response.status_code == 200:
                data = response.json()
                self.access_token = data.get('access')
                self.refresh_token = data.get('refresh')
                if self.access_token:
                    self.session.headers.update({'authorization': f'Bearer {self.access_token}'})
                    logger.info("OTP verified successfully")
                    return True
            else:
                logger.error(f"OTP verification failed: {response.status_code} - {response.text}")
                return False
        except Exception as e:
            logger.error(f"Error during OTP verification: {e}")
            return False
    
    def get_user_info(self) -> Optional[Dict]:
        try:
            response = self.session.get(f"{self.base_url}/auth/user/")
            if response.status_code == 200:
                user_data = response.json()
                logger.info(f"User authenticated: {user_data['email']}")
                return user_data
            else:
                logger.error(f"Failed to get user info: {response.status_code}")
                return None
        except Exception as e:
            logger.error(f"Error getting user info: {e}")
            return None
    
    def create_virtual_card(self, card_name: str = "Dolphin Card", style: str = "style1") -> Optional[Dict]:
        # You could also ask the user for the card_name if you wanted
        try:
            payload = {"name": card_name, "style": style}
            response = self.session.post(f"{self.base_url}/moon/card/", json=payload)
            if response.status_code == 200:
                card_data = response.json()
                logger.info("Virtual card created successfully!")
                return card_data
            else:
                logger.error(f"Card creation failed: {response.status_code} - {response.text}")
                return None
        except Exception as e:
            logger.error(f"Error creating card: {e}")
            return None
    
    def get_virtual_cards(self) -> Optional[List[Dict]]:
        try:
            response = self.session.get(f"{self.base_url}/moon/card/")
            if response.status_code == 200:
                cards_data = response.json()
                logger.info(f"Retrieved {len(cards_data)} virtual cards")
                return cards_data
            else:
                logger.error(f"Failed to get cards: {response.status_code}")
                return None
        except Exception as e:
            logger.error(f"Error getting cards: {e}")
            return None

#
# --- (END OF UNCHANGED CLASSES) ---
#


def format_card_message(card_data: Dict, email: str) -> str:
    """Format card details into a readable string for the console"""
    return f"""
🎉 VIRTUAL CARD CREATED SUCCESSFULLY!

📧 Email: {email}
💳 Card Name: {card_data.get('name', 'N/A')}
🔢 Card Number: {card_data.get('pan', 'N/A')}
📅 Expiry Date: {card_data.get('display_expiration', 'N/A')}
🔐 CVV: {card_data.get('cvv', 'N/A')}
💰 Balance: ${card_data.get('balance', '0.00')}
🎨 Card Type: {card_data.get('product_type', 'N/A')}

Card created at: {time.strftime('%Y-%m-%d %H:%M:%S')}
    """

def generate_one_card(client: AquaBTCApiClient) -> Optional[Dict]:
    """
    Wraps the complete logic for generating a single card.
    Returns card data on success, None on failure.
    """
    try:
        # Step 1: Check service status
        logger.info("📡 Checking service status...")
        if not client.check_service_status():
            logger.error("❌ Service unavailable or API URL is incorrect.")
            return None

        # Step 2: Generate temporary email
        logger.info("📧 Generating temporary email...")
        email = client.temp_mail.generate_email()
        if not email:
            logger.error("❌ Failed to generate temporary email")
            return None

        # Step 3: Request login OTP
        logger.info("🔐 Requesting login OTP...")
        if not client.login_request(email):
            logger.error("❌ Failed to request OTP")
            return None

        # Step 4: Wait for OTP
        otp_code = client.temp_mail.wait_for_otp()
        if not otp_code:
            logger.error("❌ Failed to receive OTP.")
            return None

        # Step 5: Verify OTP
        logger.info(f"🔐 Verifying OTP: {otp_code}...")
        if not client.verify_otp(email, otp_code):
            logger.error("❌ OTP verification failed")
            return None

        # Step 6: Get user info
        logger.info("👤 Getting user information...")
        user_info = client.get_user_info()
        if not user_info:
            logger.error("❌ Failed to get user information")
            return None

        # Step 7: Create virtual card
        logger.info("💳 Creating virtual card...")
        # Note: The card is still named "Dolphin Card" in the API call
        # We can change this if you want.
        card_data = client.create_virtual_card(card_name="Dolphin Card")
        
        if card_data:
            # Add email to the dict for easy formatting
            card_data['email'] = email
            return card_data
        else:
            logger.error("❌ Failed to create virtual card")
            return None
            
    except Exception as e:
        logger.error(f"❌ An unexpected error occurred during card generation: {e}")
        return None

def run_card_generation_flow():
    """Handles the logic for option 1: Create Card"""
    
    # Step 1: Ask for the API URL
    api_url = input("🌐 Please enter the API URL : ")
    
    # Simple validation
    if not (api_url.startswith("http://") or api_url.startswith("https://")):
        print("\n❌ Invalid URL. It must start with 'http://' or 'https://'.")
        print("Returning to main menu.\n")
        time.sleep(1)
        return

    # Step 2: Ask for number of cards
    try:
        num_cards_str = input("🔢 How many cards do you want to create? ")
        num_cards = int(num_cards_str)
        if num_cards <= 0:
            print("\n❌ Please enter a number greater than 0. Returning to main menu.\n")
            return
    except ValueError:
        print("\n❌ Invalid number. Returning to main menu.\n")
        return

    print("\n") # Add spacing
    logger.info(f"🚀 Initializing process to generate {num_cards} card(s) from {api_url}")
    
    # Initialize the client *with the provided URL*
    client = AquaBTCApiClient(base_url=api_url)
    cards_created = 0

    # Step 3: Run the loop
    for i in range(num_cards):
        logger.info(f"--- Generating Card {i + 1} of {num_cards} ---")
        card_data = generate_one_card(client)
        
        if card_data:
            cards_created += 1
            # Print the formatted card details
            print(format_card_message(card_data, card_data.get('email', 'N/A')))
        else:
            logger.error(f"Failed to generate card {i + 1}.")
        
        # Add a small delay between runs
        if i < num_cards - 1:
            logger.info("Waiting 5 seconds before next run...")
            time.sleep(5)
            print("\n" + "-"*20 + "\n") # Separator

    logger.info(f"✅ Process finished. Successfully created {cards_created} / {num_cards} card(s).")
    print("\nReturning to main menu...\n")
    time.sleep(2)


def main_menu():
    """Displays the main interactive menu."""
    
    print(DOLPHIN_ART) # <-- CHANGED
    print("Welcome to the 🐬 Dolphin Card Generator!") # <-- CHANGED
    print("-" * 40)
    
    while True:
        print("Please select an option:")
        print("  1. Create Card(s)")
        print("  2. Exit")
        
        choice = input("Enter your choice (1-2): ")
        
        if choice == '1':
            run_card_generation_flow()
        elif choice == '2':
            print("\nGoodbye! 👋\n") # <-- FIXED (removed \F)
            sys.exit()
        else:
            print("\n❌ Invalid choice. Please enter 1 or 2.\n")
            time.sleep(1)


if __name__ == "__main__":
    main_menu()
      
