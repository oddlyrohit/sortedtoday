"""
Sorted Today - Emergency Lead Receiver
Simple Flask backend to capture and log emergency requests for manual verification.

DEPLOYMENT OPTIONS:
1. Railway.app (easiest, free tier) - Just push this code
2. Render.com (free tier, good for testing)
3. PythonAnywhere (free tier works fine)

WHAT THIS DOES:
- Receives form submissions from landing page
- Logs to CSV file (you manually call each customer)
- Sends you an SMS alert via Twilio (optional, needs setup)
- Validates phone numbers and suburbs

NEXT STEPS AFTER DEPLOYMENT:
1. Update the landing page HTML: change the fetch URL to your deployed API
2. Add Twilio credentials if you want SMS alerts
3. Connect to Google Sheets API for easier tracking (optional)
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
import csv
import os
import re

app = Flask(__name__)
CORS(app)  # Allow requests from your landing page

# File to store leads (in production, use a database)
LEADS_FILE = 'emergency_leads.csv'

# Valid suburbs (from your selection)
VALID_SUBURBS = [
    'cranbourne', 'cranbourne-east', 'cranbourne-north', 'cranbourne-south', 
    'cranbourne-west', 'clyde', 'clyde-north', 'pakenham', 'pakenham-upper', 
    'pakenham-south', 'lyndhurst', 'narre-warren-south', 'officer', 'berwick'
]

def validate_australian_phone(phone):
    """Validate Australian mobile number format"""
    # Remove spaces and special characters
    cleaned = re.sub(r'[^\d+]', '', phone)
    
    # Australian mobile: starts with 04 or +614, has 10 digits total
    patterns = [
        r'^04\d{8}$',  # 04XX XXX XXX
        r'^\+614\d{8}$',  # +614XX XXX XXX
    ]
    
    return any(re.match(pattern, cleaned) for pattern in patterns)

def init_csv_file():
    """Initialize CSV file with headers if it doesn't exist"""
    if not os.path.exists(LEADS_FILE):
        with open(LEADS_FILE, 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                'Timestamp', 'Name', 'Phone', 'Suburb', 'Emergency Type',
                'Description', 'Urgency', 'Status', 'Notes'
            ])

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'service': 'sorted-today-api'}), 200

@app.route('/api/emergency-request', methods=['POST'])
def receive_emergency_request():
    """
    Receive emergency request from landing page
    
    Expected JSON payload:
    {
        "name": "John Smith",
        "phone": "0412 345 678",
        "suburb": "cranbourne",
        "emergencyType": "plumbing",
        "description": "Toilet blocked and overflowing",
        "urgency": "immediate",
        "timestamp": "2025-10-30T10:30:00Z",
        "source": "landing_page"
    }
    """
    try:
        data = request.get_json()
        
        # Validation
        required_fields = ['name', 'phone', 'suburb', 'emergencyType', 'description', 'urgency']
        missing_fields = [field for field in required_fields if not data.get(field)]
        
        if missing_fields:
            return jsonify({
                'success': False,
                'error': f'Missing required fields: {", ".join(missing_fields)}'
            }), 400
        
        # Validate phone number
        if not validate_australian_phone(data['phone']):
            return jsonify({
                'success': False,
                'error': 'Invalid Australian mobile number. Must be 04XX XXX XXX format.'
            }), 400
        
        # Validate suburb
        if data['suburb'].lower() not in VALID_SUBURBS:
            return jsonify({
                'success': False,
                'error': 'Sorry, we don\'t currently service that suburb.'
            }), 400
        
        # Initialize CSV if needed
        init_csv_file()
        
        # Save to CSV
        with open(LEADS_FILE, 'a', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                data['name'],
                data['phone'],
                data['suburb'],
                data['emergencyType'],
                data['description'],
                data['urgency'],
                'NEW',  # Status
                ''  # Notes (you'll fill this after calling)
            ])
        
        # TODO: Send SMS alert to your phone via Twilio
        # send_sms_alert(data)
        
        # TODO: Add to Google Sheets for easier tracking
        # add_to_google_sheets(data)
        
        print(f"[NEW LEAD] {data['emergencyType'].upper()} - {data['name']} - {data['phone']} - {data['suburb']}")
        
        return jsonify({
            'success': True,
            'message': 'Emergency request received. We\'ll call you within 5 minutes.',
            'lead_id': datetime.now().strftime('%Y%m%d%H%M%S')
        }), 200
        
    except Exception as e:
        print(f"Error processing request: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Internal server error. Please call us directly.'
        }), 500

@app.route('/api/leads', methods=['GET'])
def get_leads():
    """
    View all leads (protected endpoint - add authentication in production!)
    
    Returns leads in reverse chronological order (newest first)
    """
    # TODO: Add authentication here!!! Anyone can access this right now.
    # Use a simple API key or basic auth
    
    try:
        if not os.path.exists(LEADS_FILE):
            return jsonify({'leads': []}), 200
        
        leads = []
        with open(LEADS_FILE, 'r') as f:
            reader = csv.DictReader(f)
            leads = list(reader)
        
        # Reverse to show newest first
        leads.reverse()
        
        return jsonify({'leads': leads, 'count': len(leads)}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/leads/<timestamp>/update', methods=['PUT'])
def update_lead(timestamp):
    """
    Update lead status after calling customer
    
    PUT /api/leads/<timestamp>/update
    {
        "status": "VERIFIED|FAKE|NO_ANSWER|PRICE_SHOPPING|COMPLETED",
        "notes": "Customer confirmed, connected with tradie John"
    }
    """
    # TODO: Add authentication!!!
    
    try:
        data = request.get_json()
        status = data.get('status', '')
        notes = data.get('notes', '')
        
        # Read all leads
        leads = []
        with open(LEADS_FILE, 'r') as f:
            reader = csv.DictReader(f)
            leads = list(reader)
        
        # Find and update the lead
        updated = False
        for lead in leads:
            if lead['Timestamp'].replace('-', '').replace(':', '').replace(' ', '') == timestamp:
                lead['Status'] = status
                lead['Notes'] = notes
                updated = True
                break
        
        if not updated:
            return jsonify({'error': 'Lead not found'}), 404
        
        # Write back to CSV
        with open(LEADS_FILE, 'w', newline='') as f:
            fieldnames = leads[0].keys()
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(leads)
        
        return jsonify({'success': True, 'message': 'Lead updated'}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

def send_sms_alert(lead_data):
    """
    Send SMS alert to your phone when new lead comes in
    Requires Twilio account setup
    """
    # Uncomment and configure when you set up Twilio
    """
    from twilio.rest import Client
    
    account_sid = os.environ.get('TWILIO_ACCOUNT_SID')
    auth_token = os.environ.get('TWILIO_AUTH_TOKEN')
    twilio_phone = os.environ.get('TWILIO_PHONE_NUMBER')
    your_phone = os.environ.get('YOUR_PHONE_NUMBER')  # Your mobile
    
    client = Client(account_sid, auth_token)
    
    message = client.messages.create(
        body=f"🚨 NEW EMERGENCY LEAD\n"
             f"Type: {lead_data['emergencyType'].upper()}\n"
             f"Name: {lead_data['name']}\n"
             f"Phone: {lead_data['phone']}\n"
             f"Suburb: {lead_data['suburb']}\n"
             f"Urgency: {lead_data['urgency'].upper()}\n\n"
             f"CALL NOW TO VERIFY!",
        from_=twilio_phone,
        to=your_phone
    )
    """
    pass

if __name__ == '__main__':
    # Development server
    init_csv_file()
    app.run(debug=True, host='0.0.0.0', port=5000)
