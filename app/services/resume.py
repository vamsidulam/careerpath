import base64
import re
import requests
import os
import io
from typing import Dict, List, Any, Optional
from datetime import datetime
from urllib.parse import urlparse, parse_qs

# Optional deps
try:
    import fitz  # PyMuPDF
except Exception:
    fitz = None  # type: ignore

try:
    from pdf2image import convert_from_bytes  # requires poppler on PATH (Windows)
    import pytesseract
except Exception:
    convert_from_bytes = None  # type: ignore
    pytesseract = None  # type: ignore

try:
    from pdfminer.high_level import extract_text as pdfminer_extract_text
except Exception:
    pdfminer_extract_text = None  # type: ignore


class ResumeExtractor:
    """Extract structured data from resume files"""
    
    def __init__(self):
        self.email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        self.phone_pattern = r'(\+\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}'
        
    async def extract_resume(self, resume_file: str, file_type: str, candidate_name: str = None, email: str = None) -> Dict[str, Any]:
        """Extract resume data from file content - now supports Google Drive links"""
        
        try:
            print(f"Processing resume file of type: {file_type}")
            
            # Check if input is a Google Drive link or base64
            if self._is_google_drive_link(resume_file):
                print("Detected Google Drive link, downloading file...")
                file_content = await self._download_from_google_drive(resume_file)
                if not file_content:
                    return {
                        'candidate_name': candidate_name,
                        'email': email,
                        'file_type': file_type,
                        'extracted_at': datetime.utcnow().isoformat(),
                        'error': "Failed to download file from Google Drive"
                    }
                print(f"Downloaded file size: {len(file_content)} bytes")
            else:
                # Handle base64 content (backward compatibility)
                print("Detected base64 content, decoding...")
                print(f"Base64 content length: {len(resume_file)}")
                try:
                    file_content = base64.b64decode(resume_file)
                    print(f"Decoded file size: {len(file_content)} bytes")
                except Exception as decode_error:
                    print(f"Base64 decode error: {decode_error}")
                    return {
                        'candidate_name': candidate_name,
                        'email': email,
                        'file_type': file_type,
                        'extracted_at': datetime.utcnow().isoformat(),
                        'error': f"Base64 decode failed: {decode_error}"
                    }
            
            # Extract text based on file type
            if file_type.lower() == 'txt':
                text_content = file_content.decode('utf-8', errors='ignore')
                print(f"Extracted text length: {len(text_content)} characters")
            elif file_type.lower() == 'pdf':
                # Gather candidates
                candidates: List[str] = []
                base_text = self._extract_pdf_text(file_content)
                if base_text:
                    candidates.append(base_text)
                pmr = self._extract_with_pdfminer(file_content)
                if pmr:
                    candidates.append(pmr)
                pm_text = self._extract_with_pymupdf(file_content)
                if pm_text:
                    candidates.append(pm_text)
                ocr_text = self._ocr_pdf(file_content)
                if ocr_text:
                    candidates.append(ocr_text)
                
                # Pick best by readability, then length
                def score(t: str) -> float:
                    return (self._compute_readability(t) * 10.0) + (len(t) / 10000.0)
                text_content = max(candidates, key=score) if candidates else ""
                print(f"Selected PDF text length: {len(text_content)} readability: {self._compute_readability(text_content):.2f}")
            else:
                # For other types, try to decode as text
                text_content = file_content.decode('utf-8', errors='ignore')
                print(f"Extracted text length: {len(text_content)} characters")
            
            # Extract structured data
            extracted_data = self._parse_resume_text(text_content)
            
            # Override with provided data if available
            if candidate_name:
                extracted_data['candidate_name'] = candidate_name
            if email:
                extracted_data['email'] = email
                
            extracted_data['file_type'] = file_type
            extracted_data['extracted_at'] = datetime.utcnow().isoformat()
            
            print(f"Successfully extracted resume data for: {extracted_data.get('candidate_name', 'Unknown')}")
            return extracted_data
            
        except Exception as e:
            print(f"Error extracting resume: {e}")
            import traceback
            traceback.print_exc()
            return {
                'candidate_name': candidate_name,
                'email': email,
                'file_type': file_type,
                'extracted_at': datetime.utcnow().isoformat(),
                'error': str(e)
            }
    
    def _is_google_drive_link(self, url: str) -> bool:
        """Check if the input is a Google Drive link"""
        return 'drive.google.com' in url or url.startswith('https://drive.google.com')
    
    async def _download_from_google_drive(self, drive_url: str) -> Optional[bytes]:
        """Download file from Google Drive link"""
        try:
            file_id = self._extract_file_id_from_drive_url(drive_url)
            if not file_id:
                print("Could not extract file ID from Google Drive URL")
                return None
            
            session = requests.Session()
            base_url = "https://drive.google.com/uc?export=download"
            params = {"id": file_id}
            
            # Initial request
            response = session.get(base_url, params=params, stream=True, timeout=30)
            response.raise_for_status()
            
            # Check for confirmation token for large files
            token = None
            for key, value in response.cookies.items():
                if key.startswith("download_warning"):
                    token = value
                    break
            
            if token:
                params["confirm"] = token
                response = session.get(base_url, params=params, stream=True, timeout=30)
                response.raise_for_status()
            
            # Accumulate content in chunks
            content = b""
            for chunk in response.iter_content(32768):
                if chunk:
                    content += chunk
            
            if len(content) == 0:
                print("Downloaded content is empty; the file might be private or require login")
                return None
            
            print(f"Successfully downloaded {len(content)} bytes from Google Drive")
            return content
        except Exception as e:
            print(f"Error downloading from Google Drive: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _extract_file_id_from_drive_url(self, drive_url: str) -> Optional[str]:
        """Extract file ID from various Google Drive URL formats"""
        try:
            # Handle different Google Drive URL formats
            if '/file/d/' in drive_url:
                # Format: https://drive.google.com/file/d/FILE_ID/view
                parts = drive_url.split('/file/d/')
                if len(parts) > 1:
                    file_id = parts[1].split('/')[0]
                    return file_id
            
            elif '/open?id=' in drive_url:
                # Format: https://drive.google.com/open?id=FILE_ID
                parsed_url = urlparse(drive_url)
                query_params = parse_qs(parsed_url.query)
                if 'id' in query_params:
                    return query_params['id'][0]
            
            elif 'id=' in drive_url:
                # Format: https://drive.google.com/uc?id=FILE_ID
                parsed_url = urlparse(drive_url)
                query_params = parse_qs(parsed_url.query)
                if 'id' in query_params:
                    return query_params['id'][0]
            
            print(f"Could not extract file ID from URL: {drive_url}")
            return None
            
        except Exception as e:
            print(f"Error extracting file ID: {e}")
            return None
    
    def _parse_resume_text(self, text: str) -> Dict[str, Any]:
        """Parse resume text and extract structured information"""
        
        cleaned_text = self._clean_resume_text(text)
        sections = self._split_into_sections(cleaned_text)
        
        # Core fields
        email_match = re.search(self.email_pattern, cleaned_text)
        phone_match = re.search(self.phone_pattern, cleaned_text)
        candidate_name = self._extract_candidate_name(cleaned_text)
        
        # Section-driven extraction
        skills = self._extract_skills_from_sections(sections)
        education = self._extract_education_from_sections(sections)
        projects = self._extract_projects_from_sections(sections)
        experience = self._extract_experience(cleaned_text)
        summary = self._extract_summary_from_sections(sections)
        
        return {
            'candidate_name': candidate_name,
            'email': email_match.group() if email_match else None,
            'phone': phone_match.group() if phone_match else None,
            'location': None,
            'summary': summary,
            'experience': experience,
            'education': education,
            'skills': skills,
            'certifications': self._extract_certifications_from_sections(sections),
            'languages': self._extract_languages_from_sections(sections),
            'projects': projects,
            'achievements': self._extract_achievements_from_sections(sections),
        }

    def _split_into_sections(self, text: str) -> Dict[str, str]:
        """Split text by common resume headings using robust boundary scanning"""
        headings = [
            'summary', 'objective', 'experience', 'work experience', 'professional experience',
            'education', 'academics', 'skills', 'technical skills', 'projects', 'certifications',
            'achievements', 'awards', 'languages', 'strengths'
        ]
        # Build regex that matches a heading on its own line optionally followed by colon
        heading_regex = re.compile(r'^(?P<h>\s*(?:' + '|'.join([re.escape(h) for h in headings]) + r')\s*:?)\s*$', re.IGNORECASE | re.MULTILINE)
        sections: Dict[str, str] = {}
        matches = list(heading_regex.finditer(text))
        if not matches:
            return sections
        # Add sentinel end position
        spans = []
        for i, m in enumerate(matches):
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            key = m.group('h').strip(': ').lower()
            sections[key] = text[start:end].strip()
        return sections

    def _extract_summary_from_sections(self, sections: Dict[str, str]) -> Optional[str]:
        for key in ['summary', 'objective']:
            if key in sections and sections[key]:
                return sections[key][:600].strip()
        return None

    def _extract_skills_from_sections(self, sections: Dict[str, str]) -> List[str]:
        text = ''
        for key in ['technical skills', 'skills']:
            if key in sections:
                text += '\n' + sections[key]
        if not text:
            return []
        # Normalize bullet separators
        text = re.sub(r'[•·◦]', '\n', text)
        # Split by common delimiters
        raw_items = re.split(r'[\n,|/;]+', text)
        raw_items = [itm.strip() for itm in raw_items if itm and len(itm.strip()) > 1]
        # Normalize and filter
        common_skills = {
            'python','java','javascript','typescript','node','nodejs','react','angular','vue','html','css','docker','kubernetes','mongodb','mysql','postgres','postgresql','redis','git','aws','gcp','azure','django','flask','fastapi','spring','rest','graphql','pandas','numpy','opencv','ml','ai','nlp','go','golang','c','c++','c#','php','laravel','ruby','rails','kafka','spark','hadoop','linux','jenkins','maven','gradle','jira','figma','tailwind','bootstrap'
        }
        cleaned: List[str] = []
        for itm in raw_items:
            # keep + and # for C++ / C#
            token = re.sub(r'[^A-Za-z+#]', '', itm).lower()
            if len(token) < 2:
                continue
            if token in common_skills:
                cleaned.append(itm.title())
                continue
            # heuristics: looks like technology word
            if re.fullmatch(r'[a-z]+\+{0,2}#?', token):
                cleaned.append(itm.title())
        # de-duplicate while preserving order
        seen = set()
        unique: List[str] = []
        for c in cleaned:
            k = c.lower()
            if k not in seen:
                seen.add(k)
                unique.append(c)
        return unique[:20]

    def _extract_education_from_sections(self, sections: Dict[str, str]) -> List[Dict[str, Any]]:
        edu_text = sections.get('education') or sections.get('academics') or ''
        if not edu_text:
            return []
        # Break into lines and compact spaces
        lines = [re.sub(r'\s+', ' ', ln).strip() for ln in edu_text.split('\n') if ln.strip()]
        entries: List[Dict[str, Any]] = []
        degree_re = re.compile(r'(b\.?tech|m\.?tech|bachelor|master|b\.?e\.?|m\.?e\.?|bsc|msc|phd|diploma)', re.IGNORECASE)
        year_re = re.compile(r'(\d{4})(?:\s*[-–]\s*(\d{4}|present))?', re.IGNORECASE)
        for ln in lines:
            deg = degree_re.search(ln)
            yr = year_re.search(ln)
            if deg or yr:
                entries.append({
                    'degree': deg.group(1).upper() if deg else None,
                    'context': ln[:200]
                })
        # Fallback: if nothing matched but content exists, take first 2 lines as education summary
        if not entries and lines:
            for ln in lines[:2]:
                entries.append({'degree': None, 'context': ln[:200]})
        return entries[:5]

    def _extract_projects_from_sections(self, sections: Dict[str, str]) -> List[Dict[str, Any]]:
        proj_text = sections.get('projects') or ''
        if not proj_text:
            return []
        items: List[Dict[str, Any]] = []
        # Normalize bullets
        proj_text = re.sub(r'[•·◦]', '\n', proj_text)
        # Split into bullet-like chunks or sentences with verbs
        chunks = re.split(r'(?:\n\s*[\-\*]|\n\d+\.|\n)', '\n' + proj_text)
        for ch in chunks:
            ch = ch.strip()
            if len(ch) < 8:
                continue
            if not re.search(r'(project|developed|built|created|implemented|designed)', ch, re.IGNORECASE):
                continue
            items.append({'type': 'Project', 'description': ch[:300]})
        return items[:6]

    def _extract_certifications_from_sections(self, sections: Dict[str, str]) -> List[str]:
        txt = sections.get('certifications') or ''
        if not txt:
            return []
        parts = re.split(r'[\n,;•\-]+', txt)
        parts = [p.strip() for p in parts if len(p.strip()) > 3]
        return parts[:10]

    def _extract_languages_from_sections(self, sections: Dict[str, str]) -> List[str]:
        txt = sections.get('languages') or ''
        if not txt:
            return []
        parts = re.split(r'[\n,;•\-]+', txt)
        parts = [p.strip().title() for p in parts if 2 < len(p.strip()) < 20]
        return parts[:10]

    def _extract_achievements_from_sections(self, sections: Dict[str, str]) -> List[str]:
        txt = sections.get('achievements') or sections.get('awards') or ''
        if not txt:
            return []
        parts = re.split(r'[\n•\-]+', txt)
        parts = [p.strip() for p in parts if len(p.strip()) > 6]
        return parts[:8]
    
    def _compute_readability(self, text: str) -> float:
        try:
            if not text:
                return 0.0
            letters = len(re.findall(r'[A-Za-z]', text))
            return letters / max(1, len(text))
        except Exception:
            return 0.0

    def _clean_resume_text(self, text: str) -> str:
        """Clean resume text for better parsing (preserve newlines)."""
        # Normalize line endings
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        # Remove non-printable except tabs/newlines
        text = re.sub(r'[^\x20-\x7E\n\t]', '', text)
        # Collapse excessive spaces but keep newlines
        text = re.sub(r'[\t ]{2,}', ' ', text)
        # Collapse >2 consecutive newlines to a single newline
        text = re.sub(r'\n{3,}', '\n\n', text)
        # Trim trailing spaces on lines
        text = '\n'.join(ln.strip() for ln in text.split('\n'))
        return text.strip()
    
    def _extract_candidate_name(self, text: str) -> Optional[str]:
        """Extract candidate name from text"""
        lines = text.split('\n')
        
        # Look for name patterns in first few lines
        for i, line in enumerate(lines[:10]):
            line = line.strip()
            if line and not line.startswith(('Phone:', 'Email:', 'Address:', 'Location:', 'Phone', 'Email', 'Address', 'Location')):
                # Check if line looks like a name (1-4 words, mostly letters)
                words = line.split()
                if 1 <= len(words) <= 4:
                    # Check if most words are letters
                    letter_count = sum(1 for word in words if word.replace('.', '').replace('-', '').isalpha())
                    if letter_count >= len(words) * 0.8:  # 80% should be letters
                        return line
        
        return None
    
    def _extract_experience(self, text: str) -> List[Dict[str, Any]]:
        """Extract work experience from text with improved parsing"""
        experience = []
        
        # Look for date patterns like "2020-2023" or "Jan 2020 - Dec 2023"
        date_pattern = r'(\d{4}[-]\d{4}|[A-Za-z]{3}\s+\d{4}\s*[-]\s*[A-Za-z]{3}\s+\d{4})'
        date_matches = re.finditer(date_pattern, text)
        
        for match in date_matches:
            date_range = match.group()
            # Extract text around the date (likely company/position info)
            start_pos = max(0, match.start() - 150)
            end_pos = min(len(text), match.end() + 150)
            context = text[start_pos:end_pos]
            
            # Clean the context
            context = self._clean_context_text(context)
            
            if len(context) > 20:  # Only add if we have substantial context
                experience.append({
                    'date_range': date_range,
                    'context': context.strip(),
                    'company': self._extract_company_name(context),
                    'position': self._extract_position(context)
                })
        
        return experience[:5]  # Limit to 5 most recent experiences
    
    def _extract_education(self, text: str) -> List[Dict[str, Any]]:
        """Extract education information with improved parsing"""
        education = []
        
        # Look for degree keywords and their context
        degree_keywords = ['bachelor', 'master', 'phd', 'diploma', 'certificate', 'degree', 'btech', 'mtech']
        
        for keyword in degree_keywords:
            if keyword.lower() in text.lower():
                # Find context around the degree
                keyword_pos = text.lower().find(keyword.lower())
                start_pos = max(0, keyword_pos - 100)
                end_pos = min(len(text), keyword_pos + 150)
                context = text[start_pos:end_pos]
                
                # Clean the context
                context = self._clean_context_text(context)
                
                if len(context) > 15:  # Only add if we have substantial context
                    education.append({
                        'degree': keyword.title(),
                        'context': context.strip()
                    })
        
        return education[:3]  # Limit to 3 education entries
    
    def _extract_projects(self, text: str) -> List[Dict[str, Any]]:
        """Extract project information with improved parsing"""
        projects = []
        
        # Look for project keywords and their context
        project_keywords = ['project', 'developed', 'built', 'created', 'implemented', 'designed', 'architected']
        
        for keyword in project_keywords:
            if keyword.lower() in text.lower():
                keyword_pos = text.lower().find(keyword.lower())
                start_pos = max(0, keyword_pos - 50)
                end_pos = min(len(text), keyword_pos + 150)
                context = text[start_pos:end_pos]
                
                # Clean the context
                context = self._clean_context_text(context)
                
                if len(context) > 20:  # Only add if we have substantial context
                    projects.append({
                        'type': keyword.title(),
                        'description': context.strip()
                    })
        
        return projects[:5]  # Limit to 5 projects
    
    def _extract_location(self, text: str) -> Optional[str]:
        """Extract location information"""
        # Look for common location patterns
        location_patterns = [
            r'Location:\s*([^\n]+)',
            r'Address:\s*([^\n]+)',
            r'([A-Za-z\s]+,\s*[A-Z]{2}\s*\d{5})',  # City, State ZIP
            r'([A-Za-z\s]+,\s*[A-Za-z\s]+)'
        ]
        
        for pattern in location_patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1).strip()
        
        return None
    
    def _extract_summary(self, text: str) -> Optional[str]:
        """Extract summary/objective section"""
        summary_patterns = [
            r'Summary[:\s]*([^\n]+(?:\n[^\n]+)*)',
            r'Objective[:\s]*([^\n]+(?:\n[^\n]+)*)',
            r'Profile[:\s]*([^\n]+(?:\n[^\n]+)*)'
        ]
        
        for pattern in summary_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                summary = match.group(1).strip()
                # Limit summary length
                if len(summary) > 500:
                    summary = summary[:500] + "..."
                return summary
        
        return None
    
    def _extract_company_name(self, context: str) -> Optional[str]:
        """Extract company name from context"""
        # Simple extraction - look for capitalized words that might be company names
        words = context.split()
        for i, word in enumerate(words):
            if word.isupper() and len(word) > 2:
                return word
        return None
    
    def _extract_position(self, context: str) -> Optional[str]:
        """Extract job position from context"""
        # Look for common job title keywords
        job_titles = ['developer', 'engineer', 'manager', 'analyst', 'specialist', 'consultant']
        for title in job_titles:
            if title.lower() in context.lower():
                return title.title()
        return None
    
    def _extract_certifications(self, text: str) -> List[str]:
        """Extract certification information"""
        cert_keywords = ['certified', 'certification', 'certificate', 'accredited']
        certifications = []
        
        for keyword in cert_keywords:
            if keyword.lower() in text.lower():
                # Find context around certification
                keyword_pos = text.lower().find(keyword.lower())
                start_pos = max(0, keyword_pos - 30)
                end_pos = min(len(text), keyword_pos + 50)
                context = text[start_pos:end_pos]
                certifications.append(context.strip())
        
        return certifications[:5]
    
    def _extract_languages(self, text: str) -> List[str]:
        """Extract language information"""
        language_keywords = ['english', 'spanish', 'french', 'german', 'chinese', 'japanese', 'hindi']
        languages = []
        
        for language in language_keywords:
            if language.lower() in text.lower():
                languages.append(language.title())
        
        return languages
    
    def _extract_achievements(self, text: str) -> List[str]:
        """Extract achievements and awards"""
        achievement_keywords = ['achievement', 'award', 'recognition', 'honor', 'excellence']
        achievements = []
        
        for keyword in achievement_keywords:
            if keyword.lower() in text.lower():
                keyword_pos = text.lower().find(keyword.lower())
                start_pos = max(0, keyword_pos - 30)
                end_pos = min(len(text), keyword_pos + 100)
                context = text[start_pos:end_pos]
                achievements.append(context.strip())
        
        return achievements[:5]
    
    def _extract_skills(self, text: str) -> List[str]:
        """Extract skills from text"""
        skill_keywords = [
            'python', 'javascript', 'java', 'c++', 'c#', 'php', 'ruby', 'go', 'rust',
            'react', 'angular', 'vue', 'node.js', 'django', 'flask', 'spring',
            'mongodb', 'mysql', 'postgresql', 'redis', 'aws', 'azure', 'docker',
            'kubernetes', 'git', 'agile', 'scrum', 'machine learning', 'ai',
            'data science', 'sql', 'html', 'css', 'typescript', 'swift', 'kotlin',
            'html5', 'css3', 'bootstrap', 'jquery', 'express', 'fastapi', 'django',
            'spring boot', 'hibernate', 'junit', 'maven', 'gradle', 'jenkins',
            'gitlab', 'bitbucket', 'jira', 'confluence', 'figma', 'adobe xd'
        ]
        
        skills = []
        text_lower = text.lower()
        for skill in skill_keywords:
            if skill in text_lower:
                skills.append(skill.title())
        
        return skills
    
    def _extract_pdf_text(self, file_content: bytes) -> str:
        """Extract text from PDF file using advanced text extraction"""
        try:
            print("Starting advanced PDF text extraction...")
            
            # Strategy 1: Try to decode as text first (some PDFs have embedded text)
            try:
                text_content = file_content.decode('utf-8', errors='ignore')
                if len(text_content) > 100 and self._is_readable_text(text_content):
                    print("Found readable embedded text, cleaning...")
                    return self._clean_pdf_text(text_content)
            except:
                pass
            
            # Strategy 2: Use advanced binary text extraction
            print("Using advanced binary text extraction...")
            extracted_text = self._extract_text_from_binary_pdf(file_content)
            
            if extracted_text and len(extracted_text.strip()) > 50:
                print("Binary extraction successful, cleaning text...")
                cleaned_text = self._clean_pdf_text(extracted_text)
                if len(cleaned_text.strip()) > 50:
                    return cleaned_text
            
            # Strategy 3: Extract meaningful content patterns
            print("Extracting meaningful content patterns...")
            meaningful_content = self._extract_meaningful_content(file_content)
            if meaningful_content and len(meaningful_content.strip()) > 50:
                return meaningful_content
            
            # Strategy 4: Last resort - try to extract any readable text
            print("Using last resort text extraction...")
            fallback_text = self._extract_fallback_text(file_content)
            if fallback_text:
                return fallback_text
            
            # If all else fails, return a helpful message
            return "PDF content detected but text extraction limited. Consider using a text-based resume format for better results."
            
        except Exception as e:
            print(f"Error in PDF text extraction: {e}")
            import traceback
            traceback.print_exc()
            return f"Error extracting PDF: {e}"
    
    def _extract_text_from_binary_pdf(self, file_content: bytes) -> str:
        """Extract text from binary PDF using multiple advanced strategies"""
        extracted_text = ""
        
        # Strategy 1: Look for text blocks in PDF content
        text_patterns = [
            rb'BT\s*([^E]+)ET',           # Text blocks
            rb'\(([^)]+)\)',               # Parenthesized text
            rb'<([^>]+)>',                 # Angle bracket text
            rb'stream\s*([^e]+)endstream', # Stream content
            rb'text\s*([^>]+)',           # Text content
            rb'content\s*([^>]+)',        # Content blocks
        ]
        
        for pattern in text_patterns:
            try:
                matches = re.findall(pattern, file_content)
                for match in matches:
                    try:
                        text = match.decode('utf-8', errors='ignore')
                        if len(text) > 5 and self._is_readable_text(text):
                            extracted_text += text + " "
                    except:
                        continue
            except:
                continue
        
        # Strategy 2: Look for specific content sections with better patterns
        content_sections = [
            rb'Education[^>]*>([^<]+)',   # Education section
            rb'Experience[^>]*>([^<]+)',  # Experience section
            rb'Skills[^>]*>([^<]+)',      # Skills section
            rb'Projects[^>]*>([^<]+)',    # Projects section
            rb'Summary[^>]*>([^<]+)',     # Summary section
            rb'Objective[^>]*>([^<]+)',   # Objective section
        ]
        
        for pattern in content_sections:
            try:
                matches = re.findall(pattern, file_content, re.IGNORECASE)
                for match in matches:
                    try:
                        text = match.decode('utf-8', errors='ignore')
                        if len(text) > 10:
                            extracted_text += text + " "
                    except:
                        continue
            except:
                continue
        
        # Strategy 3: Look for human-readable text patterns
        human_text_patterns = [
            rb'([A-Za-z\s]{10,})',       # Words with 10+ characters
            rb'(\d{4}[-]\d{4})',         # Date ranges
            rb'([A-Za-z]+\s+University)', # University names
            rb'([A-Za-z]+\s+Technologies?)', # Company names
            rb'([A-Za-z]+\s+Developer)',  # Job titles
            rb'([A-Za-z]+\s+Engineer)',   # Job titles
        ]
        
        for pattern in human_text_patterns:
            try:
                matches = re.findall(pattern, file_content)
                for match in matches:
                    try:
                        text = match.decode('utf-8', errors='ignore')
                        if len(text) > 8 and self._is_readable_text(text):
                            extracted_text += text + " "
                    except:
                        continue
            except:
                continue
        
        return extracted_text
    
    def _extract_meaningful_content(self, file_content: bytes) -> str:
        """Extract meaningful content when text extraction fails"""
        try:
            # Convert to string and look for human-readable patterns
            text = file_content.decode('utf-8', errors='ignore')
            
            # Look for actual content patterns
            meaningful_patterns = [
                r'([A-Za-z\s]{8,})',                    # Words with 8+ characters
                r'(\d{4}[-]\d{4})',                     # Date ranges
                r'([A-Za-z]+\s+University)',             # University names
                r'([A-Za-z]+\s+Technologies?)',          # Company names
                r'([A-Za-z]+\s+Developer)',              # Job titles
                r'([A-Za-z]+\s+Engineer)',               # Job titles
                r'([A-Za-z]+\s+Manager)',                # Job titles
                r'([A-Za-z]+\s+Analyst)',                # Job titles
                r'([A-Za-z]+\s+Specialist)',             # Job titles
                r'([A-Za-z]+\s+Consultant)',             # Job titles
                r'([A-Za-z]+\s+Project)',                # Project references
                r'([A-Za-z]+\s+Certification)',          # Certification references
            ]
            
            meaningful_content = []
            for pattern in meaningful_patterns:
                matches = re.findall(pattern, text)
                for match in matches:
                    if len(match) > 8 and match not in meaningful_content and self._is_readable_text(match):
                        meaningful_content.append(match)
            
            if meaningful_content:
                return ' '.join(meaningful_content)
            
            return "No meaningful content patterns found in PDF"
            
        except Exception as e:
            return f"Unable to extract meaningful content: {e}"
    
    def _extract_fallback_text(self, file_content: bytes) -> str:
        """Fallback text extraction when all other methods fail"""
        try:
            # Try to find any readable text in the binary content
            text = file_content.decode('utf-8', errors='ignore')
            
            # Look for any text that looks human-readable
            lines = text.split('\n')
            readable_lines = []
            
            for line in lines:
                line = line.strip()
                # Check if line contains mostly readable characters
                if len(line) > 5:
                    readable_chars = len(re.findall(r'[A-Za-z\s]', line))
                    if readable_chars > len(line) * 0.6:  # 60% should be readable
                        readable_lines.append(line)
            
            if readable_lines:
                return '\n'.join(readable_lines[:20])  # Limit to first 20 readable lines
            
            return "No readable text found in PDF"
            
        except Exception as e:
            return f"Fallback extraction failed: {e}"
    
    def _is_readable_text(self, text: str) -> bool:
        """Check if text contains readable content vs metadata"""
        if not text or len(text) < 5:
            return False
        
        # Count readable characters vs metadata
        readable_chars = len(re.findall(r'[A-Za-z\s]', text))
        metadata_chars = len(re.findall(r'obj|endobj|BT|ET|Parent|Prev|Next|Dest|Title|XYZ|stream|endstream', text))
        
        # If we have more readable content than metadata, it's probably good
        return readable_chars > metadata_chars * 3 and readable_chars > len(text) * 0.5
    
    def _clean_pdf_text(self, text: str) -> str:
        """Clean and filter PDF extracted text to remove metadata and binary content"""
        try:
            # Remove common PDF metadata patterns
            text = re.sub(r'obj\s*\d+\s*<<[^>]*>>', '', text)
            text = re.sub(r'endobj', '', text)
            text = re.sub(r'BT\s*[^E]*ET', '', text)
            text = re.sub(r'Parent\s+\d+\s+0\s+R', '', text)
            text = re.sub(r'Prev\s+\d+\s+0\s+R', '', text)
            text = re.sub(r'Next\s+\d+\s+0\s+R', '', text)
            text = re.sub(r'Dest\s*\[[^\]]*\]', '', text)
            text = re.sub(r'Title\s*\([^)]*\)', '', text)
            text = re.sub(r'XYZ\s+\d+\s+\d+\s+\d+', '', text)
            text = re.sub(r'stream\s*[^e]*endstream', '', text)
            
            # Remove binary/hex content and control characters
            text = re.sub(r'[^\x20-\x7E\n\t]', '', text)  # Keep only printable ASCII
            text = re.sub(r'\\x[0-9a-fA-F]{2}', '', text)  # Remove hex escapes
            
            # Remove excessive whitespace
            text = re.sub(r'\s+', ' ', text)
            text = re.sub(r'\n\s*\n', '\n', text)
            
            # Remove very short lines (likely metadata)
            lines = text.split('\n')
            filtered_lines = []
            for line in lines:
                line = line.strip()
                if len(line) > 3 and not line.startswith(('obj', 'endobj', 'BT', 'ET', 'Parent', 'Prev', 'Next', 'stream')):
                    filtered_lines.append(line)
            
            cleaned_text = '\n'.join(filtered_lines)
            
            # If we still have too much metadata, try to extract only meaningful content
            if len(cleaned_text) < 100 or cleaned_text.count('obj') > 5:
                return self._extract_meaningful_content(cleaned_text.encode('utf-8'))
            
            return cleaned_text.strip()
            
        except Exception as e:
            print(f"Error cleaning PDF text: {e}")
            return text
    
    def _clean_context_text(self, text: str) -> str:
        """Clean context text for better readability"""
        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        # Remove very short words that are likely noise
        text = re.sub(r'\b\w{1,2}\b', '', text)
        # Remove common PDF artifacts
        text = re.sub(r'[^\x20-\x7E\s]', '', text)
        return text.strip()
    
    def _extract_docx_text(self, file_content: bytes) -> str:
        """Extract text from DOCX file"""
        try:
            # For now, return placeholder - can be enhanced with python-docx later
            return "DOCX content detected (text extraction not yet implemented)"
        except Exception as e:
            print(f"Error extracting DOCX text: {e}")
            return f"Error extracting DOCX: {e}"

    def _extract_with_pdfminer(self, file_content: bytes) -> str:
        """Extract text using pdfminer.six if available (pure Python)."""
        try:
            if not pdfminer_extract_text:
                return ""
            text = pdfminer_extract_text(io.BytesIO(file_content))
            return self._clean_resume_text(text or "")
        except Exception as e:
            print(f"pdfminer extraction error: {e}")
            return ""


# Create instance for use in main.py
resume_extractor = ResumeExtractor()
