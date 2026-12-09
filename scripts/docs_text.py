"""Source text for the synthetic policy documents (BRONZE layer). Each rule line = one section tag."""
PALM = """# Palm Cottage Stays - Guest Operations Policy (v3)
Owner: Dana Whitfield. Effective 2026-09-01. Synthetic document for demo purposes.

## 1. Check-in and check-out
§1.1 Check-in is at 4:00 PM and check-out is at 10:00 AM.

## 2. Cancellations and refunds
§2.1 Standard bookings: cancel 7 or more days before check-in for a 100% refund, 3 to 6 days before for a 50% refund, and less than 3 days before for no refund.
§2.2 There is no non-refundable fee.
§2.3 Staff may refund up to $300 without approval; above $300 the owner approves by text message.
§2.4 No more than $1,500 may be refunded in one day without owner review.
§2.5 Hardship requests (illness, family emergency, cancelled flights) are exceptions that only the owner can approve.
§2.6 Bookings made through Airbnb or Vrbo follow the platform's own rules and are never refunded directly.

## 3. Guest identity
§3.1 Verify a guest by the full name on the reservation before sharing a code or cancelling.

## 4. Door access
§4.1 A door code may be re-sent up to 3 times per stay.
§4.2 Remote unlock is allowed for verified guests during their stay, up to 2 times per stay, without approval.
§4.3 Early check-in up to 3 hours before 4:00 PM is allowed when the previous night is vacant; anything else needs the owner's approval by text message.

## 5. Maintenance
§5.1 Staff may open a work order up to $150 without approval; above $150 the owner approves by text message.
§5.2 Approved vendors: plumbing - Joe's Plumbing; HVAC - Island Air; electrical - Bright Electric; appliances - Fix-It Fred; wifi - Island Tech; general - Handyman Hal; cleaning - Coastal Cleaners. There is no pest control vendor.
§5.3 Any goodwill credit needs the owner's approval.
§5.4 For gas smell, smoke, flooding or a break-in, call the owner and 911 first and never wait for approval.
§5.5 Health and liability issues such as bed bugs, mold and sewage always go to the owner and are never dispatched automatically.

## 6. House information
§6.1 Pets are allowed with prior approval and a $50 per-stay fee.
§6.2 Quiet hours are 10:00 PM to 8:00 AM.
"""

SUMMIT = """# Summit Coast Collection - Guest Operations Policy (v7)
Owner: Operations Leadership. Effective 2026-10-15. Synthetic document for demo purposes.

## 1. Check-in and check-out
§1.1 Check-in is at 3:00 PM and check-out is at 11:00 AM.

## 2. Cancellations and refunds
§2.1 Standard class: cancel 14 or more days before check-in for a 100% refund, 7 to 13 days before for a 50% refund, and less than 7 days before for no refund.
§2.2 Luxury class: cancel 30 or more days before check-in for a 100% refund, 14 to 29 days before for a 50% refund, and less than 14 days before for no refund.
§2.3 A $75 administrative fee is non-refundable on every booking.
§2.4 Agents may refund up to $150 without approval; above $150 up to $1,000 needs a shift lead on Slack; above $1,000 needs Finance under the two-person rule.
§2.5 No more than $10,000 may be refunded in one day without Finance review.
§2.6 Hardship requests are exceptions that only a shift lead or higher can approve.
§2.7 Bookings made through Airbnb or Vrbo follow the platform's own rules and are never refunded directly.

## 3. Guest identity
§3.1 Verify a guest by the full name and the last 4 digits of the phone number on the reservation before sharing a code or cancelling.

## 4. Door access
§4.1 A door code may be re-sent up to 2 times per stay.
§4.2 Remote unlock requires approval from the 24/7 ops dispatcher and is limited to 1 per stay.
§4.3 Early check-in up to 2 hours before 3:00 PM is allowed when the previous night is vacant; anything else needs the ops dispatcher.

## 5. Maintenance
§5.1 Agents may open a work order up to $250 without approval; above $250 up to $1,000 needs the owner portal; above $1,000 needs Finance with a purchase order.
§5.2 Vendors come from pre-approved regional pools: plumbing - PlumbPro; HVAC - CoastHVAC; electrical - VoltCo; appliances - ApplianceDoc; wifi - NetFix; general - HandyCo; cleaning - SparkTurn; pest - BugOut.
§5.3 Agents may issue goodwill credits up to $50; above $50 needs a shift lead.
§5.4 For gas smell, smoke, flooding or a break-in, page the on-call rotation and tell the guest to call 911; never wait for approval.
§5.5 Health and liability issues such as bed bugs, mold and sewage always go to a human and are never dispatched automatically.

## 6. House information
§6.1 Standard class units allow up to 2 pets with a $100 fee; luxury class units do not allow pets.
§6.2 Quiet hours are 10:00 PM to 7:00 AM.
§6.3 One parking space is included; each additional vehicle costs $25 per night.
"""

HARBOR = """# Harbor House Rentals - Operations Playbook (v1)
Owner: Priya Menon. 40 units. Effective 2026-11-20. Synthetic document used to demo onboarding a NEW manager.

## 1. Check-in and check-out
§1.1 Check-in is at 3:00 PM and check-out is at 10:00 AM.

## 2. Cancellations and refunds
§2.1 Standard bookings: cancel 10 or more days before check-in for a 100% refund, 5 to 9 days before for a 50% refund, and less than 5 days before for no refund.
§2.2 A $40 booking fee is never refunded.
§2.3 Agents may refund up to $200 without approval; above $200 needs Priya by text message.
§2.4 Hardship requests are exceptions that only Priya can approve.

## 3. Guest identity
§3.1 Verify a guest by the full name and the last 4 digits of the phone number on the reservation before sharing a code or cancelling.

## 4. Door access
§4.1 A door code may be re-sent up to 2 times per stay.
§4.2 Remote unlock is never allowed without Priya's approval, limited to 1 per stay.
"""
# Note: Harbor says nothing about daily caps, early check-in, work orders, credits or vendors on purpose,
# so the onboarding demo shows how missing fields fall back to STRICT defaults.
