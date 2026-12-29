
from modules.auth import register_user, login_user

# Test Registration
success, message = register_user(
    "Test User",
    "testuser@gmail.com",
    "Test@12345"
)

print("Registration:", message)

# Test Login
user = login_user(
    "testuser@gmail.com",
    "Test@12345"
)

if user:
    print("Login Successful!")
    print("Welcome:", user["full_name"])
else:
    print("Login Failed!")
