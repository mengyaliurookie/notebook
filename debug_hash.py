from blog.security import pwd_context

print(f"Default scheme: {pwd_context.default_scheme()}")
print(f"Schemes: {pwd_context.schemes()}")

try:
    pw = "a" * 200
    h = pwd_context.hash(pw)
    print(f"Hash result for 200 chars: {h[:20]}...")
except Exception as e:
    print(f"Error hashing 200 chars: {e}")
