# IMS Pro – Flask Inventory Management System

## Features
- Admin panel: employees, suppliers, categories, products, sales
- Customer shop: browse, cart, checkout, order tracking
- **Order Checkout Form** – Customers fill delivery name, phone, address, and choose payment method (Cash on Delivery / Online Payment) before placing an order
- **Email Notifications:**
  - ✅ Customer gets order confirmation email with full order details
  - 🛍️ Admin gets new order alert email
  - 🚚 Customer gets a "Your order has been shipped!" email when admin marks order as Shipped

## Quick Start

```bash
pip install -r requirements.txt
python app.py
```

Visit: http://localhost:5000  
Admin: `admin` / `admin123`

## Email Setup (Required for email features)

Set these environment variables **before** running:

```bash
# Gmail SMTP (recommended)
export MAIL_USERNAME=yourapp@gmail.com
export MAIL_PASSWORD=your_gmail_app_password   # Use Gmail App Password, NOT your normal password
export ADMIN_EMAIL=youradmin@gmail.com          # Where new-order alerts are sent
```

### How to get a Gmail App Password
1. Enable 2-Step Verification on your Google account
2. Go to: Google Account → Security → 2-Step Verification → App passwords
3. Create a new app password for "Mail"
4. Use that 16-character password as `MAIL_PASSWORD`

## Project Structure

```
ims-flask/
├── app.py                      # Main application + all routes
├── requirements.txt
├── instance/
│   └── ims.db                  # Auto-created SQLite database
└── templates/
    ├── base.html
    ├── login.html
    ├── admin/
    │   ├── base_admin.html
    │   ├── dashboard.html
    │   ├── employees.html
    │   ├── suppliers.html
    │   ├── categories.html
    │   ├── products.html
    │   └── sales.html          # Updated: shows delivery address + payment method
    └── customer/
        ├── base_customer.html
        ├── shop.html
        ├── cart.html           # Updated: "Proceed to Checkout" button
        ├── checkout.html       # NEW: Delivery form + payment selection
        └── orders.html
```
