# Contributing

Thanks for taking the time to improve ValueGuard.

## Before opening a pull request

1. Open an issue for behavioral or architectural changes.
2. Keep the change focused and preserve the detector abstraction.
3. Never commit credentials, real audit data, model weights, or generated
   runtime state.
4. Add or update tests for behavior changes.

## Development setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt

cd frontend
npm ci
cd ..
```

Start the application in deterministic demo mode:

```powershell
.\scripts\start_backend.ps1 -Mode demo
.\scripts\start_frontend.ps1
```

## Required checks

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -q

cd frontend
npm run typecheck
npm run build
npm audit --audit-level=high
npm run test:e2e
```

## Pull request expectations

- Explain the user-visible behavior and trade-offs.
- Include verification evidence.
- Keep model-provider behavior behind the detector interface.
- Preserve the distinction between model output and final human decisions.
- Update API or deployment documentation when contracts change.

By contributing, you agree that your contribution is licensed under the MIT
License.
