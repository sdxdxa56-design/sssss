import sys, subprocess
TARGET = sys.argv[1] if len(sys.argv) > 1 else "10.0.4.1"
print(f"💻 بدء الفحص المحلي لـ {TARGET}...")
nmap = subprocess.run(f"nmap -F {TARGET}", shell=True, capture_output=True, text=True).stdout
print("📊 Nmap:\n", nmap)
