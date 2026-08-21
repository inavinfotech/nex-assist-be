# Nex-Assist Backend

Nex-Assist is a comprehensive **Learning Management System (LMS)** built with Django and Python, designed to streamline course delivery, enrollment, and management for educational institutions.

## 🚀 Getting Started

Follow these simple steps to get the backend server running locally.

### 1. Prerequisites
Make sure you have the following installed:
- [Python](https://www.python.org/downloads/) (3.11+ recommended)
- [pip](https://pip.pypa.io/) (Python package installer)

### 2. Installation

1. **Clone the repository** (or download the source code):
   ```bash
   git clone <repository-url>
   cd backend
   ```

2. **Create a virtual environment** (recommended to isolate dependencies):
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows use: venv\Scripts\activate
   ```

3. **Install dependencies** from the `requirements.txt` file:
   ```bash
   pip install -r requirements.txt
   ```

### 3. Database Setup

1. **Apply migrations** to create the necessary database tables:
   ```bash
   python manage.py migrate
   ```

2. **Create a superuser** (optional, for admin access):
   ```bash
   python manage.py createsuperuser
   # Follow the prompts to enter username, email, and password
   ```

### 4. Run the Server

Start the development server:
```bash
python manage.py runserver
```

The server will start on `http://localhost:8000` by default.

## 📋 Features

- **Course Management**: Create, update, and delete courses.
- **User Authentication**: Secure sign-up, login, and password reset.
- **Enrollment System**: Manage student enrollments in courses.
- **Admin Dashboard**: Built-in Django Admin for site management.

## 🛠️ Tech Stack

- **Framework**: [Django 4.x](https://www.djangoproject.com/)
- **Language**: Python 3.x
- **Database**: SQLite (default), PostgreSQL/MySQL supported
- **Authentication**: Django's built-in auth system
