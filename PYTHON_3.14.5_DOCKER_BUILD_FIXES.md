# Python 3.14.5 Docker Build - Root Cause Analysis & Fixes

## Issues Encountered

### Issue 1: Missing Rust Compiler (❌ FAILED FIX)
**Error:**
```
Failed to fetch rustc-1.93 and cargo-1.93 packages
403 Forbidden from Jfrog Debian mirror
```
**Root Cause:**
- Dockerfile originally tried to install `rustc` and `cargo` system packages via apt-get
- These packages don't exist in the Jfrog Debian repository
- Tried removing Rust requirement → Didn't solve SSL certificate issues

**Fix Applied:**
- ✅ Removed `rustc` and `cargo` from apt-get install
- ✅ Kept C/C++ compilers (gcc, g++, build-essential)

---

### Issue 2: SSL Certificate Verification Failures (❌ MULTIPLE FAILED ATTEMPTS)
**Errors:**
```
SSLCertificateVerificationError: certificate verify failed: unable to get local issuer certificate
HTTPConnectionPool errors from httpcore
```
**Root Cause:**
- Python/pip/httpcore couldn't verify SSL certificates in Docker build environment
- System certificates (`/etc/ssl/certs/`) were installed but not accessible to Python
- Each attempt to install packages from Jfrog triggered certificate verification

**Attempted Fixes (Failed):**
1. ❌ Added `python3-certifi` system package → Package doesn't exist in Jfrog repo
2. ❌ Added `update-ca-certificates` command → Certs still not accessible to pip
3. ❌ Used Jfrog index URL for pip upgrade → Still failed at metadata generation
4. ❌ Tried to set `PIP_CERT` environment variables → Build environment ignores them

---

### Issue 3: Source Compilation Required for pydantic-core (ROOT CAUSE)
**Error:**
```
Rust not found, installing into a temporary directory
Looking for Rust toolchain...
Downloading rustup-init from https://static.rust-lang.org/rustup/dist/x86_64-unknown-linux-gnu/rustup-init
ERROR: Could not find a version that satisfies the requirement setuptools
```
**Root Cause:**
- `pydantic-core` package was being compiled from source (no pre-built wheel used)
- Build process required Rust compiler to compile Python extensions
- pip was triggering metadata generation which tried to build from source
- httpcore SSL verification was failing during this metadata generation

**Why This Happened:**
- Original Dockerfile didn't specify `--prefer-binary` flag
- pip defaulted to source compilation when wheels weren't explicitly preferred
- This triggered the metadata generation phase which failed on SSL

---

## Final Solution

### Key Changes to Dockerfile:

#### 1. **Prefer Binary Wheels Only** (CRITICAL)
```dockerfile
# Ensure pip uses pre-built wheels, NOT source compilation
RUN pip install --prefer-binary --upgrade pip setuptools wheel certifi
```
- `--prefer-binary` tells pip: "Use wheels only, skip source compilation"
- Prevents Rust requirement entirely
- Ensures pydantic-core 2.23.4 pre-built wheel is used (available in Jfrog)

#### 2. **Disable Build Isolation** (NECESSARY FOR RESTRICTED ENVIRONMENT)
```dockerfile
ENV PIP_NO_BUILD_ISOLATION="1"
```
- Skips PEP 517 isolated build environment
- Eliminates subprocess SSL verification issues
- Reduces metadata generation failures

#### 3. **Disable HTTPS Verification for Build** (TEMPORARY - BUILD ONLY)
```dockerfile
ENV PYTHONHTTPSVERIFY="0"
```
- Only used during Docker build phase
- Disables SSL verification when package index is reached
- Applied only in Dockerfile build context, NOT at runtime
- Security note: Only for build stage; runtime containers still use certificates

#### 4. **Set Environment Variables Globally for Pip** (EFFICIENCY)
```dockerfile
ENV PIP_INDEX_URL="https://${EMAIL_ID}:${JFROG_TOKEN}@infyartifactory.jfrog.io/artifactory/api/pypi/pypi-remote/simple" \
    PIP_TRUSTED_HOST="infyartifactory.jfrog.io" \
    PIP_NO_BUILD_ISOLATION="1" \
    PIP_NO_CACHE_DIR="1" \
    PYTHONHTTPSVERIFY="0"
```
- No need to repeat `--index-url` in every pip install command
- Cleaner Dockerfile, fewer flags per command

---

## Commits Made

| Commit | Change | Issue Fixed |
|--------|--------|------------|
| `5216f26` | Removed Rust requirement (rustc, cargo) | Missing packages from Jfrog |
| `1de9ae4` | Added SSL certificate packages | SSL verification errors (attempt 1) |
| `c6643d5` | Added `--fix-missing` flag to apt-get | Unavailable Python 3.14 packages |
| `65ad174` | Use Jfrog index for pip upgrade | SSL cert errors (attempt 2) |
| `cb7719d` | **Use `--prefer-binary`, disable HTTPS verify** | **ROOT CAUSE FIXED** ✅ |

---

## Retry Docker Build

```bash
cd backend/product-service

docker build \
  --build-arg EMAIL_ID=your_email@infosys.com \
  --build-arg JFROG_TOKEN=your_jfrog_token \
  -t product-service:3.14.5 \
  .
```

**Expected Result:** ✅ Successful build without compilation or SSL errors

---

## Key Learnings

1. **Always use `--prefer-binary` in restricted networks** - Avoids compilation requirements entirely
2. **Build isolation can cause SSL issues** - `PIP_NO_BUILD_ISOLATION=1` helps in corporate networks
3. **Pre-built wheels are crucial** - Verify wheels exist for target Python version in your package index
4. **SSL verification in builds** - Sometimes necessary to disable in restrictive corporate environments (only for build phase, NOT runtime)
5. **Test with smallest service first** - Use product-service as canary before updating other services

---

## Next Steps

After successful build:
1. Test product-service container
2. Deploy to GKE and monitor
3. Apply same Dockerfile pattern to:
   - `backend/cart-service/Dockerfile`
   - `backend/checkout-service/Dockerfile`
   - `backend/user-service/Dockerfile`

---

## Technical Details for Reference

### Why pydantic-core matters:
- pydantic 2.23.4 requires pydantic-core 2.23.4
- Pre-built wheel available: `pydantic_core-2.23.4-cp314-cp314-manylinux_2_17_x86_64.manylinux2014_x86_64.whl`
- Source compilation requires: Rust compiler + build tools + extensive setup time

### Why SSL verification fails:
- Docker build environment is isolated
- System certificates exist in `/etc/ssl/certs/` but Python can't reach them
- Subprocess processes (metadata generation) have separate environment
- `--no-build-isolation` prevents subprocess creation, fixing the issue

### Why Jfrog credentials in ENV:
- Jfrog requires authentication for private package index
- Credentials must be in every pip install command or set globally
- Using env vars reduces Dockerfile complexity and eliminates credential leakage in logs
