#!/usr/bin/env python3
"""
Django Application Deployment Script for Linux VPS

This script automates the deployment of Django applications on new Linux VPS instances.
It handles package installation, virtual environment setup, Nginx configuration,
Gunicorn service setup, SSL certificate configuration, firewall rules, and performance tuning.

Requirements:
- Python 3.6+
- Root privileges (script assumes it runs as root)
- Ubuntu/Debian-based Linux distribution

Usage:
1. Copy config.example.json to config.json and customize the values
2. Run: python3 setup.py

Author: DevOps Automation Assistant
"""

import json
import os
import pathlib
import subprocess
import sys
from typing import Dict, Any


class DjangoDeployer:
    """Main deployment class for Django applications."""

    def __init__(self, config_path: str = "config.json"):
        self.config = self.load_config(config_path)
        self.validate_config()
        self.project_root = pathlib.Path(self.config["project_root"])
        self.venv_path = pathlib.Path(self.config["venv_path"])

    def load_config(self, config_path: str) -> Dict[str, Any]:
        """Load configuration from JSON file."""
        try:
            with open(config_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            print(f"Error: Configuration file '{config_path}' not found.")
            print("Please copy config.example.json to config.json and customize the values.")
            sys.exit(1)
        except json.JSONDecodeError as e:
            print(f"Error: Invalid JSON in configuration file: {e}")
            sys.exit(1)

    def validate_config(self) -> None:
        """Validate configuration values."""
        required_keys = ["project_name", "domain", "ssl_email", "project_root", "venv_path", "django_settings_module", "repository_url"]
        for key in required_keys:
            if key not in self.config:
                print(f"Error: Missing required configuration key: {key}")
                sys.exit(1)

        # Validate paths
        project_root = pathlib.Path(self.config["project_root"])
        venv_path = pathlib.Path(self.config["venv_path"])

        if not project_root.is_absolute():
            print("Error: project_root must be an absolute path")
            sys.exit(1)

        if not venv_path.is_absolute():
            print("Error: venv_path must be an absolute path")
            sys.exit(1)

        # Validate domain format (basic check)
        domain = self.config["domain"]
        if not domain or "." not in domain:
            print("Error: Invalid domain format")
            sys.exit(1)

        # Validate email format (basic check)
        email = self.config["ssl_email"]
        if "@" not in email or "." not in email:
            print("Error: Invalid email format")
            sys.exit(1)

        # Validate git repo URL (basic check)
        repository_url = self.config["repository_url"]
        if not repository_url.startswith(("http://", "https://", "git@")):
            print("Error: Invalid git repository URL format")
            sys.exit(1)

    def run_command(self, cmd: list, cwd: str = None, check: bool = True) -> subprocess.CompletedProcess:
        """Run a shell command with error handling."""
        try:
            result = subprocess.run(
                cmd,
                cwd=cwd,
                check=check,
                capture_output=True,
                text=True
            )
            return result
        except subprocess.CalledProcessError as e:
            print(f"Command failed: {' '.join(cmd)}")
            print(f"Error output: {e.stderr}")
            if check:
                sys.exit(1)
            return e

    def update_system(self) -> None:
        """Update system packages."""
        print("Updating system packages...")
        self.run_command(["apt", "update"])
        self.run_command(["apt", "upgrade", "-y"])

    def install_packages(self) -> None:
        """Install required system packages."""
        print("Installing required packages...")
        packages = [
            "python3", "python3-pip", "python3-venv",
            "nginx", "certbot", "python3-certbot-nginx",
            "ufw", "fail2ban", "git"
        ]
        self.run_command(["apt", "install", "-y"] + packages)

    def setup_virtual_environment(self) -> None:
        """Create and setup Python virtual environment."""
        print("Setting up Python virtual environment...")
        if self.venv_path.exists():
            print(f"Virtual environment already exists at {self.venv_path}")
            return

        # Create project directory if it doesn't exist
        self.project_root.parent.mkdir(parents=True, exist_ok=True)

        # Create virtual environment
        self.run_command(["python3", "-m", "venv", str(self.venv_path)])

        # Upgrade pip
        pip_path = self.venv_path / "bin" / "pip"
        self.run_command([str(pip_path), "install", "--upgrade", "pip"])

    def install_django_dependencies(self) -> None:
        """Install Django and project dependencies."""
        print("Installing Django and dependencies...")
        pip_path = self.venv_path / "bin" / "pip"

        # Install Django, Daphne, and database adapter
        self.run_command([str(pip_path), "install", "daphne", "channels"])

        # Install from requirements.txt if it exists
        requirements_file = self.project_root / f"{self.config['project_name']}/requirements.txt"
        if requirements_file.exists():
            print(f"Installing dependencies from {requirements_file}")
            self.run_command([str(pip_path), "install", "-r", str(requirements_file)])
        else:
            print("Warning: requirements.txt not found in project repository")

    def clone_project_repo(self) -> None:
        """Clone the Django project repository."""
        print("Cloning Django project repository...")

        # Create parent directory if it doesn't exist
        self.project_root.parent.mkdir(parents=True, exist_ok=True)

        # Clone the repository
        if self.project_root.exists():
            print(f"Project directory already exists at {self.project_root}")
            return

        self.run_command(["git", "clone", self.config["repository_url"], str(self.project_root)])

        # Set proper ownership
        self.run_command(["chown", "-R", "www-data:www-data", str(self.project_root)])

    def setup_django_project(self) -> None:
        """Setup Django project structure and configuration."""
        print("Setting up Django project...")

        # Clone repository first
        self.clone_project_repo()

        # Verify manage.py exists
        manage_py = self.project_root / "manage.py"
        if not manage_py.exists():
            print("Error: manage.py not found in cloned repository")
            sys.exit(1)

    def configure_nginx(self) -> None:
        """Configure Nginx for the Django application."""
        print("Configuring Nginx...")

        nginx_config = f"""
server {{
    listen 80;
    server_name {self.config["domain"]};
    client_max_body_size 100M;

    location = /favicon.ico {{ access_log off; log_not_found off; }}

    location /static/ {{
        alias {self.project_root}/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }}

    location /media/ {{
        alias {self.project_root}/media/;
        expires 1y;
        add_header Cache-Control "public";
    }}

    location / {{
        include proxy_params;
        proxy_pass http://127.0.0.1:8000;
        proxy_read_timeout 300s;
        proxy_connect_timeout 75s;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }}
}}
"""

        config_path = pathlib.Path("/etc/nginx/sites-available") / self.config["domain"]
        with open(config_path, 'w') as f:
            f.write(nginx_config)

        # Enable site
        enabled_path = pathlib.Path("/etc/nginx/sites-enabled") / self.config["domain"]
        if not enabled_path.exists():
            enabled_path.symlink_to(config_path)

        # Remove default site if it exists
        default_site = pathlib.Path("/etc/nginx/sites-enabled/default")
        if default_site.exists():
            default_site.unlink()

        # Test and reload Nginx
        self.run_command(["nginx", "-t"])
        self.run_command(["systemctl", "reload", "nginx"])

    def setup_daphne(self) -> None:
        """Setup Daphne service for ASGI support."""
        print("Setting up Daphne service...")

        service_config = f"""
[Unit]
Description=Daphne daemon for {self.config["domain"]}
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory={self.project_root}
Environment="PATH={self.venv_path}/bin"
Environment="DJANGO_SETTINGS_MODULE={self.config["django_settings_module"]}"
ExecStart={self.venv_path}/bin/daphne --bind 0.0.0.0 --port 8000 --websocket_timeout 86400 {self.config["django_settings_module"].split(".")[0]}.asgi:application
Restart=always

[Install]
WantedBy=multi-user.target
"""

        service_path = pathlib.Path("/etc/systemd/system") / f"daphne-{self.config['domain']}.service"
        with open(service_path, 'w') as f:
            f.write(service_config)

        # Enable and start service
        self.run_command(["systemctl", "daemon-reload"])
        self.run_command(["systemctl", "enable", f"daphne-{self.config['domain']}"])
        self.run_command(["systemctl", "start", f"daphne-{self.config['domain']}"])

    def setup_ssl(self) -> None:
        """Setup SSL certificate with Let's Encrypt."""
        print("Setting up SSL certificate...")

        # Stop Nginx temporarily for certbot
        self.run_command(["systemctl", "stop", "nginx"])

        # Obtain certificate
        self.run_command([
            "certbot", "certonly", "--standalone",
            "-d", self.config["domain"],
            "--email", self.config["ssl_email"],
            "--agree-tos", "--non-interactive"
        ])

        # Start Nginx again
        self.run_command(["systemctl", "start", "nginx"])

        # Configure Nginx for SSL
        ssl_config = f"""
server {{
    listen 80;
    server_name {self.config["domain"]};
    return 301 https://$server_name$request_uri;
}}

server {{
    listen 443 ssl http2;
    server_name {self.config["domain"]};
    client_max_body_size 100M;

    ssl_certificate /etc/letsencrypt/live/{self.config["domain"]}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/{self.config["domain"]}/privkey.pem;

    # SSL security settings
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512:ECDHE-RSA-AES256-GCM-SHA384:DHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;

    # HSTS
    add_header Strict-Transport-Security "max-age=63072000; includeSubDomains; preload";

    location = /favicon.ico {{ access_log off; log_not_found off; }}

    location /static/ {{
        alias {self.project_root}/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }}

    location /media/ {{
        alias {self.project_root}/media/;
        expires 1y;
        add_header Cache-Control "public";
    }}

    location / {{
        include proxy_params;
        proxy_pass http://127.0.0.1:8000;
        proxy_read_timeout 300s;
        proxy_connect_timeout 75s;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }}
}}
"""

        config_path = pathlib.Path("/etc/nginx/sites-available") / self.config["domain"]
        with open(config_path, 'w') as f:
            f.write(ssl_config)

        # Reload Nginx
        self.run_command(["nginx", "-t"])
        self.run_command(["systemctl", "reload", "nginx"])

    def setup_firewall(self) -> None:
        """Setup firewall rules."""
        print("Setting up firewall...")

        # Enable UFW
        self.run_command(["ufw", "--force", "enable"])

        # Allow SSH, HTTP, HTTPS
        self.run_command(["ufw", "allow", "ssh"])
        self.run_command(["ufw", "allow", "80"])
        self.run_command(["ufw", "allow", "443"])

        # Reload firewall
        self.run_command(["ufw", "reload"])

    def tune_system(self) -> None:
        """Apply system performance tuning."""
        print("Applying system performance tuning...")

        sysctl_config = """
# Network tuning for high traffic
net.core.somaxconn = 65536
net.ipv4.tcp_max_syn_backlog = 65536
net.ipv4.ip_local_port_range = 1024 65535
net.ipv4.tcp_tw_reuse = 1
net.ipv4.tcp_fin_timeout = 15
net.core.netdev_max_backlog = 5000

# Memory tuning
vm.swappiness = 10
vm.dirty_ratio = 60
vm.dirty_background_ratio = 2

# File system tuning
fs.file-max = 2097152
"""

        sysctl_path = pathlib.Path("/etc/sysctl.d/99-django-tuning.conf")
        with open(sysctl_path, 'w') as f:
            f.write(sysctl_config)

        # Apply sysctl settings
        self.run_command(["sysctl", "-p", str(sysctl_path)])

    def run(self) -> None:
        """Run the complete deployment process."""
        print("Starting Django deployment...")

        self.update_system()
        self.install_packages()
        self.setup_virtual_environment()
        self.setup_django_project()
        self.install_django_dependencies()
        self.configure_nginx()
        self.setup_daphne()
        self.setup_ssl()
        self.setup_firewall()
        self.tune_system()

        print("Deployment completed successfully!")
        print(f"Your Django application is now running at https://{self.config['domain']}")


def main():
    """Main entry point."""
    if len(sys.argv) > 1:
        config_path = sys.argv[1]
    else:
        config_path = "config.json"

    deployer = DjangoDeployer(config_path)
    deployer.run()


if __name__ == "__main__":
    main()