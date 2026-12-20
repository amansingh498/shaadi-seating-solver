# Third-Party Credits and Licenses

All third-party open-source libraries, frameworks, and cloud SDKs used in **Shaadi Seating Solver** are credited below. No proprietary or unlicensed third-party code or assets are used.

| Name | Version | License | URL | Where Used |
|---|---|---|---|---|
| Google OR-Tools (`ortools`) | 9.15+ | Apache-2.0 | https://github.com/google/or-tools | `backend/solver/cpsat_model.py` (CP-SAT constraint solver) |
| AWS SAM (`aws-sam-cli`) | Serverless Application Model | Apache-2.0 | https://github.com/aws/aws-sam-cli | `template.yaml` (infrastructure-as-code deployment) |
| AWS SDK for Python (`boto3`) | Python 3.12 runtime built-in | Apache-2.0 | https://github.com/boto/boto3 | `backend/functions/*` (DynamoDB, Step Functions, Bedrock Runtime, SNS) |
| Python | 3.12 (Lambda) / 3.14 (local tests) | PSF-2.0 | https://www.python.org/ | Backend solver, verifier, Lambda handlers, scripts |
| pytest | 9.x | MIT | https://github.com/pytest-dev/pytest | `backend/tests/` (solver & verifier test suite) |
| React | 18.x / 19.x | MIT | https://react.dev/ | `frontend/` UI components |
| Vite | 6.x / 7.x | MIT | https://vitejs.dev/ | `frontend/` build tool & dev server |
| TypeScript | 5.x | Apache-2.0 | https://www.typescriptlang.org/ | `frontend/` type-safe app source |
| Tailwind CSS | 3.x / 4.x | MIT | https://tailwindcss.com/ | `frontend/` styling |
| Lucide React (`lucide-react`) | Latest | ISC | https://lucide.dev/ | `frontend/` UI icons (heaters, doors, wheelchairs, status) |
| AWS Lambda Python 3.12 Base Image | `public.ecr.aws/lambda/python:3.12` | Apache-2.0 / Amazon Linux 2023 | https://gallery.ecr.aws/lambda/python | `backend/functions/solve/Dockerfile` |
