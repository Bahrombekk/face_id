#!/usr/bin/env bash
# One-time VPS bootstrap script.
# Run as root on a fresh Ubuntu server:
#   sudo bash scripts/server-setup.sh
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/YOUR_ORG/YOUR_REPO.git}"
DEPLOY_DIR="/var/www/face-ndt"
DEPLOY_USER="${SUDO_USER:-ubuntu}"

echo "=== [1/6] Install Docker ==="
apt-get update -qq
apt-get install -y -qq ca-certificates curl gnupg lsb-release git

# Add Docker's official GPG key and repo
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
    | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
chmod a+r /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
  https://download.docker.com/linux/ubuntu \
  $(lsb_release -cs) stable" \
  | tee /etc/apt/sources.list.d/docker.list > /dev/null

apt-get update -qq
apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-compose-plugin

echo "=== [2/6] Add ${DEPLOY_USER} to docker group ==="
usermod -aG docker "$DEPLOY_USER"

echo "=== [3/6] Clone repository to ${DEPLOY_DIR} ==="
if [[ -d "$DEPLOY_DIR/.git" ]]; then
    echo "  Repo already exists, pulling latest..."
    git -C "$DEPLOY_DIR" pull origin main
else
    git clone "$REPO_URL" "$DEPLOY_DIR"
fi
chown -R "${DEPLOY_USER}:${DEPLOY_USER}" "$DEPLOY_DIR"

echo "=== [4/6] Run setup.sh (generates secrets + per-service .env files) ==="
cd "$DEPLOY_DIR"
bash setup.sh

echo "=== [5/6] Append registry variables to root .env ==="
ROOT_ENV="${DEPLOY_DIR}/.env"
if ! grep -q "^REGISTRY=" "$ROOT_ENV" 2>/dev/null; then
    cat >> "$ROOT_ENV" <<'EOF'

# ── Container Registry ────────────────────────────────────────
REGISTRY=ghcr.io
IMAGE_PREFIX=your_github_username/faceid
IMAGE_TAG=latest

# GHCR credentials for server-side docker pull (read:packages scope)
GHCR_USER=your_github_username
GHCR_TOKEN=ghp_your_personal_access_token_read_packages_scope
EOF
    echo "  Appended registry vars. Edit ${ROOT_ENV} to fill in real values."
else
    echo "  Registry vars already present in ${ROOT_ENV}, skipping."
fi

echo "=== [6/6] Ensure SSH password authentication is enabled ==="
# GitHub Actions uses password auth — make sure sshd allows it
SSHD_CONFIG="/etc/ssh/sshd_config"
if grep -q "^PasswordAuthentication no" "$SSHD_CONFIG" 2>/dev/null; then
    sed -i 's/^PasswordAuthentication no/PasswordAuthentication yes/' "$SSHD_CONFIG"
    systemctl reload sshd
    echo "  Enabled PasswordAuthentication in sshd_config."
else
    echo "  PasswordAuthentication already enabled (or not explicitly disabled)."
fi

SERVER_IP=$(curl -s ifconfig.me 2>/dev/null || echo '<your-server-ip>')
SERVER_PORT=$(grep -E "^Port " "$SSHD_CONFIG" 2>/dev/null | awk '{print $2}' || echo "22")

echo ""
echo "================================================================"
echo "  Setup complete! Next steps:"
echo ""
echo "  1. Edit ${DEPLOY_DIR}/.env — fill in GHCR_USER, GHCR_TOKEN,"
echo "     IMAGE_PREFIX (e.g. your_github_username/faceid)"
echo ""
echo "  2. Add these 4 secrets to your GitHub repo"
echo "     (Settings → Secrets and variables → Actions):"
echo ""
echo "     HOST     = ${SERVER_IP}"
echo "     USERNAME = ${DEPLOY_USER}"
echo "     PASSWORD = <SSH password for ${DEPLOY_USER}>"
echo "     PORT     = ${SERVER_PORT}"
echo ""
echo "  3. Push a commit to main — the pipeline will run automatically."
echo "================================================================"
