from email_validator import validate_email, EmailNotValidError

# A small list of common disposable email domains
DISPOSABLE_DOMAINS = {
    'mailinator.com', '10minutemail.com', 'guerrillamail.com',
    'tempmail.com', 'yopmail.com', 'trashmail.com'
}

def is_valid_email(email):
    try:
        # Validate syntax and basic domain resolution
        valid = validate_email(email, check_deliverability=False)
        domain = valid.domain.lower()
        
        # Check against disposable list
        if domain in DISPOSABLE_DOMAINS:
            return False, "Disposable email addresses are not allowed."
            
        return True, valid.normalized
    except EmailNotValidError as e:
        return False, str(e)
