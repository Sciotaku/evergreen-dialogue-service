# Simple Python Backend Template - FastAPI

This repository is a barebones optional Python backend starter pack for new DALI projects. Installation and setup instructions are included below. You should eventually customize this README file with project-specific documentation.

# Running Locally

- Assumes Python3 is installed on your machine
- `pip install -r requirements.txt`
- `python3 run.py`

## Deployment to Render

Follow [these docs](https://docs.render.com/deploy-fastapi) for reference.

1. Create a new `Web Service` on Render, and give Render permission to access your backend repo.

2. Provide the following values during service creation:

- Runtime: Python
- Build Command: `pip install -r requirements.txt`
- Start Command	`uvicorn app:app --host 0.0.0.0 --port $PORT`
- Configure Environment Variables: minimally, set `API_KEY`

## Architecture
### Tech Stack
  - [FastAPI](https://fastapi.tiangolo.com/)

### Style
[Describe notable code style conventions]

### Data Models
[Brief description of typical data models.]

[Detailed description should be moved to the repo's Wiki page]

#### Unit / Integration Testing

TBD

## Authors
* Firstname Lastname 'YY, role

## Acknowledgments
We would like to thank [anyone you would like to acknowledge] for [what you would like to acknowledge them for].

---
Designed and developed by [@DALI Lab](https://github.com/dali-lab)

### Template

- Isabella Hochschild '25
