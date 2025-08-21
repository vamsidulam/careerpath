# Mentor Bot API

A FastAPI-based service that extracts profile data from LinkedIn, GitHub, and CodeChef URLs and stores the results in MongoDB.

## Features

- **GitHub**: Extracts repositories with live links, stars, forks, languages, and topics
- **CodeChef**: Extracts global rank, country rank, solved problems count, and certificates
- **LinkedIn**: Currently limited due to anti-scraping measures (see notes below)
- **MongoDB Storage**: All extracted data is stored in the `CareerMentor.Extracts` collection

## LinkedIn Data Extraction

**Current Status**: LinkedIn data extraction is limited due to LinkedIn's anti-scraping measures. The service attempts to scrape public pages but may return `null` for most profiles.

**Options for LinkedIn Data**:
1. **LeadMagic API** (requires paid subscription): Set `LEADMAGIC_API_KEY` environment variable
2. **Proxycurl API** (requires paid subscription): Set `PROXYCURL_API_KEY` environment variable
3. **Manual Data Entry**: Users can manually input LinkedIn data through other means

## Setup

1. **Clone and install dependencies**:
```bash
git clone <repository>
cd dataextraction
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

2. **Configure environment variables**:
```bash
# Required for MongoDB
export MONGO_URL="mongodb+srv://username:password@cluster.mongodb.net/CareerMentor?retryWrites=true&w=majority"

# Optional: GitHub token for higher rate limits
export GITHUB_TOKEN="your_github_token"

# Optional: LinkedIn APIs (paid services)
export LEADMAGIC_API_KEY="your_leadmagic_api_key"
export PROXYCURL_API_KEY="your_proxycurl_api_key"

# Optional: Timeout settings
export REQUEST_TIMEOUT_SECONDS="30"
```

3. **Run the server**:
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## API Usage

### Extract Profile Data

```bash
curl -X POST "http://localhost:8000/extract" \
  -H "Content-Type: application/json" \
  -d '{
    "linkedin_url": "https://www.linkedin.com/in/username/",
    "github_url": "https://github.com/username",
    "codechef_url": "https://www.codechef.com/users/username"
  }'
```

### Health Check

```bash
curl "http://localhost:8000/health"
```

### API Documentation

Visit `http://localhost:8000/docs` for interactive API documentation.

## Data Storage

All extracted data is stored in MongoDB:
- **Database**: `CareerMentor`
- **Collection**: `Extracts`
- **Document Structure**: Each document contains the input URLs as keys and the extracted data from all sources

## Response Format

```json
{
  "linkedin": {
    "bio": "Profile bio/headline",
    "certifications": ["Cert 1", "Cert 2"],
    "achievements": ["Achievement 1", "Achievement 2"]
  },
  "github_repos": [
    {
      "name": "repo-name",
      "description": "Repository description",
      "html_url": "https://github.com/user/repo",
      "live_link": "https://live-demo.com",
      "stargazers_count": 100,
      "forks_count": 50,
      "language": "Python",
      "topics": ["topic1", "topic2"]
    }
  ],
  "codechef": {
    "global_rank": 1000,
    "country_rank": 100,
    "solved_problems": 50,
    "certificates": ["Certificate 1", "Certificate 2"]
  }
}
```

## Troubleshooting

### LinkedIn Data Not Extracting
- LinkedIn blocks most automated scraping attempts
- Consider using paid APIs like LeadMagic or Proxycurl
- Check server logs for specific error messages

### MongoDB Connection Issues
- Ensure `MONGO_URL` is correctly set
- Verify network connectivity to MongoDB Atlas
- Check that the database and collection exist

### CodeChef Data Issues
- Some profiles may not have public ranks or certificates
- The service handles missing data gracefully

## Development

The project structure:
```
app/
├── __init__.py
├── config.py          # Configuration management
├── schemas.py         # Pydantic models
├── validators.py      # URL validation
├── db.py             # MongoDB connection
├── repositories.py   # Database operations
├── main.py           # FastAPI application
└── services/
    ├── __init__.py
    ├── github.py     # GitHub data extraction
    ├── linkedin.py   # LinkedIn data extraction
    └── codechef.py   # CodeChef data extraction
```
