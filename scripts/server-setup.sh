#!/usr/bin/env bash
# One-time VPS bootstrap script.
# Run as root on a fresh Ubuntu server:
#   sudo bash scripts/server-setup.sh
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/Bahrombekk/face_id.git}"
BRANCH="${BRANCH:-main}"
DEPLOY_USER="${SUDO_USER:-ubuntu}"
# Deploy user'ning home'i ichida: root'siz git pull/build qilinadi va CI ham
# shu yo'lni ishlatadi (.github/workflows/deploy.yml → $HOME/face-ndt).
DEPLOY_DIR="${DEPLOY_DIR:-/home/${DEPLOY_USER}/face-ndt}"

echo "=== [1/5] Install Docker ==="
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

echo "=== [2/5] Add ${DEPLOY_USER} to docker group ==="
usermod -aG docker "$DEPLOY_USER"

echo "=== [3/5] Clone repository to ${DEPLOY_DIR} ==="
if [[ -d "$DEPLOY_DIR/.git" ]]; then
    echo "  Repo already exists, pulling latest..."
    git -C "$DEPLOY_DIR" pull origin "$BRANCH"
else
    git clone --branch "$BRANCH" "$REPO_URL" "$DEPLOY_DIR"
fi
chown -R "${DEPLOY_USER}:${DEPLOY_USER}" "$DEPLOY_DIR"

echo "=== [4/5] Run setup.sh (generates secrets + SSL cert) ==="
cd "$DEPLOY_DIR"
bash setup.sh

echo "=== [5/5] Ensure SSH password authentication is enabled ==="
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
echo "  1. Birinchi deploy'ni shu yerda ishga tushiring:"
echo ""
echo "         cd ${DEPLOY_DIR} && bash scripts/deploy.sh"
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
echo "     Boshqa branch'ni deploy qilish: Actions -> CI/CD Pipeline ->"
echo "     Run workflow (branch tanlanadi)."
echo "================================================================"
