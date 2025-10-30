# DevOps automation script

A comprehensive automation script for deploying Django applications on server instances.

## Features

- **Git Repository Cloning**: Automatically clones your Django project from Git
- **ASGI Support**: Uses Daphne for full ASGI support including WebSockets and HTTP/2
- **SSL/TLS**: Automatic Let's Encrypt SSL certificate setup
- **Nginx Configuration**: Optimized reverse proxy with WebSocket support
- **Security**: UFW firewall configuration and security hardening
- **Performance**: System tuning for high-traffic scenarios (1000+ RPS)
- **Dependency Management**: Installs all dependencies from `requirements.txt`

## Requirements

- Ubuntu/Debian-based Linux distribution
- Python 3.6+
- Root privileges (script runs as root)
- Valid domain name pointing to your VPS

## Quick Start

1. **Clone this repository:**
   ```bash
   git clone https://github.com/ipungg-junior/prosetup.git
   cd prosetup
   ```

2. **Configure your deployment:**
   ```bash
   cp config.example.json config.json
   # Edit config.json with your settings
   ```

3. **Run the deployment script:**
   ```bash
   sudo python3 setup.py
   ```

## Configuration

Edit `config.json` with your specific settings:

```json
{
  "project_name": "yourproject",
  "domain": "yourdomain.com",
  "ssl_email": "your-email@example.com",
  "project_root": "/var/www/yourproject",
  "venv_path": "/var/www/yourproject/venv",
  "django_settings_module": "yourproject.settings",
  "repository_url": "https://github.com/user/yourproject.git"
}
```

### Configuration Parameters

- `project_name`: Name of your Django project (used for requirements.txt path)
- `domain`: Your domain name (must point to VPS IP)
- `ssl_email`: Email for Let's Encrypt notifications
- `project_root`: Absolute path where project will be cloned
- `venv_path`: Absolute path for Python virtual environment
- `django_settings_module`: Django settings module path
- `repository_url`: Git repository URL to clone

## What the Script Does

1. **System Updates**: Updates all system packages
2. **Package Installation**: Installs required packages (Nginx, Certbot, Git, etc.)
3. **Git Clone**: Clones your Django project repository
4. **Virtual Environment**: Creates and configures Python virtual environment
5. **Dependencies**: Installs Django, Daphne, Channels, and project dependencies
6. **Nginx Setup**: Configures reverse proxy with WebSocket support
7. **Daphne Service**: Sets up systemd service for Daphne ASGI server
8. **SSL Setup**: Obtains and configures Let's Encrypt certificates
9. **Firewall**: Configures UFW with necessary rules
10. **Performance Tuning**: Applies sysctl optimizations for high traffic

## Project Structure Requirements

Your Django project must have:

- `manage.py` in the root directory
- `requirements.txt` in the project root (or in a subdirectory matching `project_name`)
- ASGI application configured (typically `yourproject.asgi:application`)

## ASGI Configuration

Ensure your Django project has ASGI support:

```python
# yourproject/asgi.py
import os
import django
from channels.routing import get_default_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'yourproject.settings')
django.setup()
application = get_default_application()
```

## Security Features

- Files owned by `www-data` user
- UFW firewall with minimal open ports SSH, HTTP, HTTPS (HTTPS Recomendded)
- SSL/TLS with modern cipher suites
- Security-focused sysctl settings

## Performance Optimizations

- HTTP/2 support
- WebSocket proxying
- Optimized Nginx configuration
- System tuning for high concurrency
- Connection pooling and keep-alive

## Monitoring

After deployment, monitor your services:

```bash
# Check Daphne service status
sudo systemctl status daphne-yourdomain.com

# Check Nginx status
sudo systemctl status nginx

# View logs
sudo journalctl -u daphne-yourdomain.com -f
sudo tail -f /var/log/nginx/error.log
```

## Troubleshooting

### Common Issues

1. **Domain not resolving**: Ensure DNS points to your VPS IP
2. **SSL certificate failure**: Check domain DNS and firewall settings
3. **Daphne not starting**: Verify ASGI configuration in Django project
4. **Requirements.txt not found**: Check file path matches `project_name` setting

### Logs and Debugging

- Daphne logs: `journalctl -u daphne-yourdomain.com`
- Nginx logs: `/var/log/nginx/`
- Script output: Run with verbose output

## Updating Your Application

To update your deployed application:

```bash
# SSH to your VPS
cd /path/to/yourproject
sudo -u www-data git pull
sudo systemctl restart daphne-yourdomain.com
```

## Backup Strategy
Consider implementing backups for:
- Database (if using PostgreSQL/MySQL)
- Static/media files
- SSL certificates
- Configuration files

## Support

This script is designed for Ubuntu/Debian systems. For other distributions, modify package installation commands accordingly.

## Contributing

Contributions welcome! Please test thoroughly on staging environments before production deployment.