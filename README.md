# Patient Portal – Django

## Project Overview

Patient Portal is a Django-based web application designed to manage patient appointments and provider interactions.

Patients can view, confirm, and cancel appointments, while providers can manage and update appointment schedules.

### Technology Stack

- Python 3.11.5
- Django 5.2.17
- SQLite3
- Django Templates
- Django Forms

## Setup Steps

### 1. Clone the repository

```bash
git clone https://github.com/Savaimaheshwari/patient-portal-django.git
cd patient-portal-django
```

### 2. Create a virtual environment

```bash
python3.11 -m venv venv
```

### 3. Activate the virtual environment

```bash
source venv/bin/activate
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Run migrations

```bash
python manage.py migrate
```

### 6. Load initial data

The following command creates initial **Provider** and **Patient** data:

```bash
python manage.py seed_data
```

### 7. Create a superuser

```bash
python manage.py createsuperuser
```

### 8. Run the development server

```bash
python manage.py runserver
```

### 9. Open the application

Application:

```text
http://127.0.0.1:8000/
```

Django Admin:

```text
http://127.0.0.1:8000/admin/
```

## AI Assistance

AI was used as a development assistant during the implementation of this project.

The prompts and AI assistance used during development are documented in:

```text
ai_prompt.pdf
```