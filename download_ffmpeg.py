import os
import zipfile
import urllib.request
import shutil

FFMPEG_URL = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
ZIP_NAME = "ffmpeg.zip"
EXTRACT_DIR = "ffmpeg_temp"
TARGET_DIR = "ffmpeg"

def download_ffmpeg():
    print(f"Downloading FFmpeg from {FFMPEG_URL}...")
    urllib.request.urlretrieve(FFMPEG_URL, ZIP_NAME)
    print("Download complete.")

    print("Extracting...")
    with zipfile.ZipFile(ZIP_NAME, 'r') as zip_ref:
        zip_ref.extractall(EXTRACT_DIR)
    
    # Find the bin directory
    bin_dir = None
    for root, dirs, files in os.walk(EXTRACT_DIR):
        if "bin" in dirs:
            bin_dir = os.path.join(root, "bin")
            break
            
    if bin_dir:
        if not os.path.exists(TARGET_DIR):
            os.makedirs(TARGET_DIR)
        
        # Copy ffmpeg.exe and ffprobe.exe
        for file in ["ffmpeg.exe", "ffprobe.exe"]:
            src = os.path.join(bin_dir, file)
            dst = os.path.join(TARGET_DIR, file)
            if os.path.exists(src):
                shutil.copy2(src, dst)
                print(f"Copied {file} to {TARGET_DIR}")
    
    # Cleanup
    print("Cleaning up...")
    os.remove(ZIP_NAME)
    shutil.rmtree(EXTRACT_DIR)
    print("Done. FFmpeg binaries are in 'ffmpeg/' folder.")

if __name__ == "__main__":
    download_ffmpeg()
