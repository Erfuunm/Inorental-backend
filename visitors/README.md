# Visitor Booking System

This module implements a visitor booking system that integrates with YouCanBookMe to provide pre-filled booking URLs for property viewings.

## Features

1. **Visitor Management**: Store visitor information including their YouCanBookMe booking URL
2. **Property-Visitor Assignment**: Assign multiple visitors to properties
3. **Booking URL Generation**: Generate pre-filled booking URLs with guest information
4. **Telegram Integration**: Send booking notifications with visitor information and booking URLs
5. **Unique Code System**: Each booking gets a unique 5-digit code for tracking

## Models

### Visitor
- `first_name`, `last_name`: Visitor's name
- `email`: Visitor's email address
- `phone`: Visitor's phone number
- `booking_url`: YouCanBookMe base URL (e.g., https://ashikaa3f.youcanbook.me/)
- `status`: Visitor status (new, returning, converted, lost)

### Property
- `visitors`: Many-to-many relationship with Visitor model

### Booking
- `selected_visitor`: Foreign key to Visitor (optional)
- `unique_code`: 5-digit unique identifier for the booking

## API Endpoints

### Get Property Visitors
```
GET /api/properties/{property_id}/visitors/
```
Returns all visitors assigned to a specific property.

### Get Visitor Booking URL
```
GET /api/visitors/{visitor_id}/booking_url/?booking_id={booking_id}
```
Generates a pre-filled booking URL for a specific visitor and booking.

### Create Booking with Visitor
```
POST /api/bookings/create_booking/
{
    "property_id": 1,
    "check_in_date": "2025-01-15",
    "check_out_date": "2025-01-22",
    "num_guests": 2,
    "total_price": 1000.00,
    "visitor_id": 1  // Optional
}
```

## Booking URL Format

The generated booking URL includes the following pre-filled parameters:

- `FNAME`: Guest's full name
- `Q1`: 5-digit unique booking code
- `jumpDate`: Check-in date (YYYY-MM-DD)
- `i`: Unique identifier (itt_{unique_code}-{booking_id})
- `EMAIL`: Guest's email (if available)
- `PHONE`: Guest's phone (if available)
- `PROPERTY`: Property name

Example URL:
```
https://ashikaa3f.youcanbook.me/?FNAME=John%20Doe&Q1=12345&jumpDate=2025-01-15&i=itt_12345-1&EMAIL=john@example.com&PHONE=1234567890&PROPERTY=Test%20Property
```

## Telegram Integration

When a booking is created with a selected visitor, the telegram message includes:

- Property information
- Guest information
- Booking code
- Visitor information
- Generated booking URL

## Usage Example

1. Create a visitor with their YouCanBookMe URL
2. Assign the visitor to properties
3. When creating a booking, optionally select a visitor
4. The system automatically generates a pre-filled booking URL
5. The telegram notification includes the visitor information and booking URL

## Management Commands

### Test Visitor Booking
```bash
python manage.py test_visitor_booking
```
This command creates test data and demonstrates the booking URL generation functionality. 