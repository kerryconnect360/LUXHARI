import os
import hashlib
from datetime import timedelta
from flask import Flask, request
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv

load_dotenv()

db = SQLAlchemy()


def create_app():
    app = Flask(__name__, instance_relative_config=True, static_folder='static')
    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(os.path.join(app.root_path, '..', 'uploads'), exist_ok=True)

    # No extra SECRET_KEY environment variable is required. A stable key is derived
    # from the existing admin environment values so login sessions survive Render restarts.
    username = os.getenv('USER_NAME', 'admin')
    password = os.getenv('USER_PASSWORD', 'change-this-password')
    app.config['SECRET_KEY'] = hashlib.sha256(f'{username}::{password}::LUXHARI'.encode()).hexdigest()
    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=7)
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    # Render serves the live site over HTTPS; secure cookies keep the admin session reliable.
    # For local HTTP development, set LUXHARI_LOCAL_HTTP=1 to disable the secure flag.
    app.config['SESSION_COOKIE_SECURE'] = os.getenv('LUXHARI_LOCAL_HTTP', '').strip() != '1'
    database_url = os.getenv('DATABASE_URL')
    if database_url and database_url.startswith('postgres://'):
        database_url = database_url.replace('postgres://', 'postgresql://', 1)
    app.config['SQLALCHEMY_DATABASE_URI'] = database_url or 'sqlite:///' + os.path.join(app.instance_path, 'luxhari.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['UPLOAD_FOLDER'] = os.path.abspath(os.path.join(app.root_path, '..', 'uploads'))
    # Keep normal image/video uploads capped at the original 100 MB. Only the
    # authenticated backup-restore endpoint accepts larger ZIP archives.
    app.config['MAX_CONTENT_LENGTH'] = 100 * 1024 * 1024

    @app.before_request
    def set_request_upload_limit():
        # Flask 3.1 supports a per-request limit. Backup archives may be larger,
        # but the larger limit is not inherited by ordinary storefront uploads.
        request.max_content_length = (500 if request.endpoint in {'admin.restore_backup', 'admin.restore_sqlite_backup'} else 100) * 1024 * 1024

    db.init_app(app)

    from .routes import public_bp, admin_bp
    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')

    with app.app_context():
        from .models import Setting
        db.create_all()
        # Additive, data-preserving migration for customer replies on existing installations.
        from sqlalchemy import inspect, text
        try:
            columns = {column['name'] for column in inspect(db.engine).get_columns('customer_message')}
            if 'reply' not in columns:
                with db.engine.begin() as connection:
                    connection.execute(text("ALTER TABLE customer_message ADD COLUMN reply TEXT NOT NULL DEFAULT ''"))
        except Exception:
            # Never prevent the storefront from booting because an optional migration failed.
            app.logger.exception('Could not apply customer reply migration')
        # Additive variant columns keep existing product and order rows intact.
        try:
            inspector = inspect(db.engine)
            product_columns = {column['name'] for column in inspector.get_columns('product')}
            order_item_columns = {column['name'] for column in inspector.get_columns('order_item')}
            with db.engine.begin() as connection:
                if 'colors' not in product_columns:
                    connection.execute(text("ALTER TABLE product ADD COLUMN colors VARCHAR(200) NOT NULL DEFAULT ''"))
                if 'variant' not in order_item_columns:
                    connection.execute(text("ALTER TABLE order_item ADD COLUMN variant VARCHAR(180) NOT NULL DEFAULT ''"))
        except Exception:
            app.logger.exception('Could not apply product variant migration')
        # Separate runway playlist from the two editorial campaign positions.
        try:
            advert_columns = {column['name'] for column in inspect(db.engine).get_columns('advert')}
            if 'runway' not in advert_columns:
                with db.engine.begin() as connection:
                    connection.execute(text('ALTER TABLE advert ADD COLUMN runway BOOLEAN NOT NULL DEFAULT FALSE'))
                    # Preserve the previous behaviour for existing active video adverts.
                    connection.execute(text("UPDATE advert SET runway = TRUE WHERE media_type IN ('video', 'mp4', 'webm') AND active = TRUE"))
        except Exception:
            app.logger.exception('Could not apply independent runway playlist migration')
        # Add campaign timing and transition controls without replacing existing adverts.
        try:
            advert_columns = {column['name'] for column in inspect(db.engine).get_columns('advert')}
            with db.engine.begin() as connection:
                if 'transition' not in advert_columns:
                    connection.execute(text("ALTER TABLE advert ADD COLUMN transition VARCHAR(20) NOT NULL DEFAULT 'fade'"))
                if 'starts_at' not in advert_columns:
                    connection.execute(text('ALTER TABLE advert ADD COLUMN starts_at DATETIME'))
                if 'ends_at' not in advert_columns:
                    connection.execute(text('ALTER TABLE advert ADD COLUMN ends_at DATETIME'))
        except Exception:
            app.logger.exception('Could not apply campaign scheduling migration')
        defaults = {
            'site_name': 'LUXHARI',
            'tagline': 'Wear what inspires you.',
            'business_phone': '',
            'whatsapp': '254757817361',
            'contact_email': '',
            'delivery_text': 'Delivery options and timing are confirmed after checkout.',
            'payment_instructions': 'Make your payment using the details shown below, then enter your payment reference.',
            'screen_recorder_enabled': '1',
            'payment_image': '',
            'logo': '',
            "categories_enabled": "School Uniforms,School Uniform Materials,Women\'s Fashion,Men\'s Fashion,Wedding & Occasion,Suits & Tailoring,Clothing,Brands / Collections,Materials,Home & Living,Carpets & Rugs,Curtains & Blinds,Accessories,Watches & Jewellery,Bags & Accessories,Footwear,Beauty & Care,On Model,Inspiration",
        }
        for key, value in defaults.items():
            if not Setting.query.filter_by(key=key).first():
                db.session.add(Setting(key=key, value=value))
        whatsapp_setting = Setting.query.filter_by(key='whatsapp').first()
        if whatsapp_setting and not whatsapp_setting.value.strip():
            whatsapp_setting.value = '254757817361'
        category_setting = Setting.query.filter_by(key='categories_enabled').first()
        if category_setting:
            current_categories = [x.strip() for x in category_setting.value.split(',') if x.strip()]
            from .catalogue_expansion import CATEGORIES
            for new_category in CATEGORIES:
                if new_category not in current_categories:
                    current_categories.append(new_category)
            category_setting.value = ','.join(current_categories)
        # Never seed fictitious stock or prices during a production restart. Existing catalogue rows remain untouched.
        # Refresh only the known generated starter-photo pool; owner-uploaded photos are excluded by the seeder.
        from .seed_catalog import refresh_starter_model_images
        refresh_starter_model_images()
        from .catalogue_expansion import ensure_expanded_catalogue, quarantine_unreviewed_seed_products
        quarantine_unreviewed_seed_products()
        ensure_expanded_catalogue()
        from .models import Advert
        # Campaigns are owner-managed; never inject placeholder advertising into production.
        db.session.commit()

    @app.context_processor
    def inject_site():
        from .models import Setting
        settings = {s.key: s.value for s in Setting.query.all()}
        enabled = [x.strip() for x in settings.get('categories_enabled', '').split(',') if x.strip()]
        from .models import CustomerMessage, WebsiteLead
        from .catalogue_expansion import CATEGORY_PRESENTATION
        category_cards = [item for item in CATEGORY_PRESENTATION if item['name'] in enabled]
        return {'site': settings, 'enabled_categories': enabled, 'category_cards': category_cards, 'unread_message_count': CustomerMessage.query.filter_by(status='New').count(), 'website_lead_count': WebsiteLead.query.count()}

    return app
