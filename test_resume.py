import requests
import base64

# Test with a simple text resume
resume_text = """Name: VamsiDulam
Email: vamsidulam11@gmail.com
Phone: +919999999999

Skills:
- Python
- JavaScript
- React
- MongoDB
- Java
- HTML/CSS

Experience:
2020-2023: Software Developer at TechCorp
- Developed web applications using React and Python
- Worked with MongoDB database

Education:
Bachelor's Degree in Computer Science
- Graduated from University of Technology

Projects:
- Built a career mentor application
- Developed multiple web applications
- Created portfolio websites

Certifications:
- Python Developer Certification
- MongoDB Database Administrator
"""

# Convert to base64
resume_base64 = base64.b64encode(resume_text.encode('utf-8')).decode('utf-8')

# Test payload
payload = {
    "resume_file": resume_base64,
    "file_type": "txt",
    "candidate_name": "VamsiDulam",
    "email": "vamsidulam11@gmail.com"
}

print("Testing resume extraction endpoint...")
print(f"Base64 content length: {len(resume_base64)}")
print(f"Original text length: {len(resume_text)} characters")

try:
    response = requests.post(
        "http://localhost:8000/extract-resume",
        json=payload,
        headers={"Content-Type": "application/json"}
    )
    
    print(f"Response Status: {response.status_code}")
    print(f"Response: {response.json()}")
    
except Exception as e:
    print(f"Error: {e}")
