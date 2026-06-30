import os
import zipfile

def zipdir(path, ziph, exclude_dirs):
    # ziph is zipfile handle
    for root, dirs, files in os.walk(path):
        # Exclude directories
        dirs[:] = [d for d in dirs if d not in exclude_dirs]
        for file in files:
            file_path = os.path.join(root, file)
            # Add file to zip relative to the root directory
            ziph.write(file_path, os.path.relpath(file_path, path))

if __name__ == '__main__':
    zip_filename = 'marketing/AutoPilot-ML-Installer-Windows.zip'
    exclude = ['.git', 'venv', '__pycache__', 'memory_data', 'generated_apps', 'logs', 'marketing']
    
    print(f"Creating {zip_filename}...")
    with zipfile.ZipFile(zip_filename, 'w', zipfile.ZIP_DEFLATED) as zipf:
        zipdir('.', zipf, exclude)
    print("Done!")
