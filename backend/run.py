# run.py - Application entry point
import os
from dotenv import load_dotenv
load_dotenv()

from app import create_app

app = create_app(os.getenv('FLASK_ENV', 'development'))

if __name__ == '__main__':
    # Development server only
    # In production, use gunicorn: gunicorn -w 4 -b 0.0.0.0:5000 run:app
    app.run(
        host='0.0.0.0',
        port=int(os.getenv('PORT', 5000)),
        debug=os.getenv('FLASK_ENV') == 'development'
    )