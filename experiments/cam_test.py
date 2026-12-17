import subprocess
from datetime import datetime

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
filename = f"snap_{stamp}.jpg"
subprocess.run(["fswebcam", "-r", "640x480", "-S", "10", "--no-banner", filename])
print(f"Saved {filename}")


