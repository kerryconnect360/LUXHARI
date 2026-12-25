import os
import uuid
import hmac
import json
import zipfile
import shutil
import sqlite3
import tempfile
from io import BytesIO
from datetime import datetime, date, timezone
from functools import wraps
from decimal import Decimal
from flask import Blueprint, current_app, render_template, request, redirect, url_for, session, flash, send_from_directory, abort, jsonify, Response
from werkzeug.utils import secure_filename
from . import db
from .models import Product, Order, OrderItem, Setting, SiteVisit, Advert, CustomerMessage, WebsiteLead
from .catalogue_expansion import CATEGORIES, CATEGORY_PRESENTATION, CATEGORY_SEO

public_bp = Blueprint('public', __name__)
admin_bp = Blueprint('admin', __name__)

STATUSES = ['Pending', 'Payment initiated', 'Paid', 'Processing', 'Ready / Shipped', 'Completed', 'Cancelled']
ALLOWED_EXT = {'jpg', 'jpeg', 'png', 'webp'}
ALLOWED_AD_EXT = ALLOWED_EXT | {'mp4', 'webm'}


def get_setting(key, default=''):
    row = Setting.query.filter_by(key=key).first()
    return row.value if row else default


def admin_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin.login', next=request.path))
        return fn(*args, **kwargs)
    return wrapped


def save_upload(file_storage, prefix='image'):
    if not file_storage or not file_storage.filename:
        return ''
    ext = file_storage.filename.rsplit('.', 1)[-1].lower() if '.' in file_storage.filename else ''
    if ext not in ALLOWED_EXT:
        return ''
    filename = f"{prefix}-{uuid.uuid4().hex[:12]}.{ext}"
    path = os.path.join(current_app.config['UPLOAD_FOLDER'], secure_filename(filename))
    file_storage.save(path)
    return filename


def money(value):
    return f"KSh {value:,.2f}"


def parse_local_datetime(value):
    from datetime import datetime
    value = (value or '').strip()
    if not value:
        return None
    try:
        # Treat admin-entered local schedule times as Nairobi local wall time; store as naive value.
        return datetime.fromisoformat(value).replace(tzinfo=None)
    except ValueError:
        return None


def advert_is_scheduled(ad, now):
    start = ad.starts_at.replace(tzinfo=None) if ad.starts_at else None
    end = ad.ends_at.replace(tzinfo=None) if ad.ends_at else None
    return (start is None or start <= now) and (end is None or end >= now)


@public_bp.after_app_request
def cache_bundled_runway_assets(response):
    # Versioned static runway files are safe to keep in the browser HTTP cache.
    # The service worker deliberately bypasses video bytes so Range requests work normally.
    if request.path.startswith('/static/runway/'):
        response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
    return response


@public_bp.before_app_request
def count_storefront_visit():
    if request.path.startswith('/admin') or request.path.startswith('/static') or request.path.startswith('/media'):
        return
    from datetime import date
    visitor = session.get('luxhari_visitor')
    if not visitor:
        visitor = uuid.uuid4().hex
        session['luxhari_visitor'] = visitor
    today = date.today().isoformat()
    try:
        if not SiteVisit.query.filter_by(visitor_key=visitor, visit_date=today).first():
            db.session.add(SiteVisit(visitor_key=visitor, visit_date=today))
            db.session.commit()
    except Exception:
        db.session.rollback()


@public_bp.route('/')
def home():
    selected = request.args.get('category', '').strip()
    query = Product.query.filter_by(archived=False).filter(Product.price > 0, Product.image.isnot(None), Product.image != '')
    enabled = [x.strip() for x in get_setting('categories_enabled', '').split(',') if x.strip()]
    if selected == 'Inspiration':
        # Inspiration remains editorial only; never surface it as a purchasable catalogue.
        query = query.filter(Product.id == -1)
    elif selected and selected in CATEGORIES and selected in enabled:
        query = query.filter_by(category=selected)
    elif not selected:
        query = query.filter(Product.category != 'Inspiration')
    page = max(1, request.args.get('page', 1, type=int) or 1)
    pagination = query.order_by(Product.featured.desc(), Product.created_at.desc()).paginate(page=page, per_page=48, error_out=False)
    from datetime import datetime
    now = datetime.utcnow()
    ads = [ad for ad in Advert.query.filter_by(active=True, runway=False).order_by(Advert.sort_order.asc(), Advert.created_at.desc()).all() if advert_is_scheduled(ad, now)][:2]
    # Only real uploaded video campaigns are allowed in the first-screen runway.
    # Multiple active clips play sequentially; still-image adverts never become slides.
    hero_ads = [ad for ad in Advert.query.filter_by(active=True, media_type='video', runway=True).order_by(Advert.sort_order.asc(), Advert.created_at.desc()).all() if advert_is_scheduled(ad, now)]
    # Only serve compact, owner-uploaded local runway clips. Older external or oversized
    # videos remain in Authority, but cannot silently make the storefront download tens
    # of megabytes on a phone. The bundled responsive film is the safe default.
    eligible_hero_ads = []
    upload_root = os.path.realpath(current_app.config['UPLOAD_FOLDER'])
    for ad in hero_ads:
        media_file = (ad.media_file or '').strip()
        if not media_file or media_file.startswith(('http://', 'https://')):
            continue
        media_path = os.path.realpath(os.path.join(upload_root, media_file))
        try:
            if os.path.commonpath([upload_root, media_path]) != upload_root:
                continue
            if os.path.getsize(media_path) <= 4 * 1024 * 1024:
                eligible_hero_ads.append(ad)
        except (OSError, ValueError):
            continue
    if eligible_hero_ads:
        hero_video_urls = [url_for('public.media', filename=a.media_file) for a in eligible_hero_ads]
    else:
        from .runway import runway_urls
        hero_video_urls = runway_urls(current_app)
    uniforms = Product.query.filter_by(category='School Uniforms', archived=False).filter(Product.price > 0, Product.image.isnot(None), Product.image != '').order_by(Product.featured.desc(), Product.created_at.desc()).limit(8).all()
    selected_meta = next((item for item in CATEGORY_PRESENTATION if item['name'] == selected), None)
    page_title = (f"{selected} in Kenya | LUXHARI" if selected else 'LUXHARI Kenya | Luxury Fashion, Uniforms, Tailoring & Interiors')
    page_description = CATEGORY_SEO.get(selected, 'LUXHARI Kenya — a considered house of Black-led fashion editorial, school uniforms, weddingwear, tailoring, fabrics, carpets, curtains, jewellery, footwear and beauty.')
    page_keywords = ', '.join([selected, 'Kenya', 'Nairobi', 'LUXHARI', 'online shopping Kenya', 'WhatsApp orders'] if selected else ['LUXHARI', 'luxury fashion Kenya', 'school uniforms Kenya', 'wedding clothes Kenya', 'fabrics Kenya', 'curtains Kenya', 'carpets Kenya', 'watches Kenya', 'jewellery Kenya', 'website design Kenya'])
    return render_template('home.html', products=pagination.items, pagination=pagination, categories=CATEGORIES, selected=selected, selected_meta=selected_meta, ads=ads, hero_ads=hero_ads, hero_video_urls=hero_video_urls, uniforms=uniforms, page_title=page_title, page_description=page_description, page_keywords=page_keywords)


@public_bp.post('/message')
def send_message():
    name = request.form.get('name', '').strip() or 'Guest'
    email = request.form.get('email', '').strip()
    subject = request.form.get('subject', '').strip() or 'Website enquiry'
    message = request.form.get('message', '').strip()
    if (email and '@' not in email) or len(message) < 4:
        flash('Please enter a valid email address if provided, and include a message.', 'error')
        return redirect(request.referrer or url_for('public.home'))
    db.session.add(CustomerMessage(name=name[:180], email=email[:180], subject=subject[:220], message=message[:5000]))
    db.session.commit()
    flash('Your message has reached LUXHARI. We will be in touch.', 'success')
    return redirect(request.referrer or url_for('public.home'))


@public_bp.post('/website-enquiry')
def website_enquiry():
    name = request.form.get('name', '').strip() or 'Guest'
    phone = request.form.get('phone', '').strip()
    email = request.form.get('email', '').strip()
    project_type = request.form.get('type', '').strip()
    pages = request.form.get('pages', '').strip()
    features = request.form.get('features', '').strip()
    budget = request.form.get('budget', '').strip()
    if not project_type:
        flash('Choose the kind of website project you have in mind.', 'error')
        return redirect(url_for('public.home'))
    lead = WebsiteLead(name=name[:180], phone=phone[:60], email=email[:180], project_type=project_type[:180], pages=pages[:180], features=features[:500], budget=budget[:100])
    db.session.add(lead)
    db.session.commit()
    brief = [f"Hello LUXHARI Digital Studio, I would like to discuss a website project.", f"Name: {name}", f"Phone: {phone}", f"Email: {email}", f"Project: {project_type}", f"Pages/content: {pages}", f"Features: {features}", f"Budget: {budget}", f"Reference: Website enquiry #{lead.id}"]
    from urllib.parse import quote
    return redirect('https://wa.me/254757817361?text=' + quote('\n'.join(brief)))


@public_bp.get('/robots.txt')
def robots():
    body = "User-agent: *\nAllow: /\nDisallow: /admin/\nSitemap: https://luxhari.co.ke/sitemap.xml\n"
    return Response(body, mimetype='text/plain')


@public_bp.get('/sitemap.xml')
def sitemap():
    from datetime import datetime
    urls = [url_for('public.home', _external=True), url_for('public.about', _external=True), url_for('public.website_studio', _external=True)]
    enabled_categories = [x.strip() for x in get_setting('categories_enabled', '').split(',') if x.strip()]
    urls += [url_for('public.home', category=category, _external=True) for category in CATEGORIES if category in enabled_categories and category != 'Inspiration']
    urls += [url_for('public.product', product_id=item.id, _external=True) for item in Product.query.filter_by(archived=False).filter(Product.price > 0, Product.image.isnot(None), Product.image != '', Product.category != 'Inspiration').all()]
    xml = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    for address in urls:
        xml += '<url><loc>' + address.replace('&', '&amp;') + '</loc></url>'
    xml += '</urlset>'
    return Response(xml, mimetype='application/xml')


@public_bp.route('/product/<int:product_id>')
def product(product_id):
    item = Product.query.get_or_404(product_id)
    if item.archived or item.price <= 0 or not item.image or item.category == 'Inspiration':
        abort(404)
    related = Product.query.filter(Product.category == item.category, Product.id != item.id, Product.archived.is_(False), Product.price > 0, Product.image.isnot(None), Product.image != '').order_by(Product.created_at.desc()).limit(4).all()
    page_title = f"{item.name} | {item.category} in Kenya | LUXHARI"
    page_description = (f"Explore {item.name} from LUXHARI Kenya. Enquire to confirm size, colour, materials, current availability and final price." if item.custom_order else (item.description or f"Explore {item.name} from LUXHARI Kenya."))[:300]
    page_keywords = ', '.join([item.name, item.category, 'Kenya', 'Nairobi', 'LUXHARI', 'order on WhatsApp'])
    return render_template('product.html', product=item, related=related, page_title=page_title, page_description=page_description, page_keywords=page_keywords)


@public_bp.get('/api/runway-playlist')
def runway_playlist():
    # Returns only verified local MP4 files; never asks the browser to play a download endpoint.
    from .runway import runway_urls
    return jsonify({'videos': runway_urls(current_app)})


@public_bp.route('/media/<path:filename>')
def media(filename):
    response = send_from_directory(current_app.config['UPLOAD_FOLDER'], filename)
    response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
    return response


@public_bp.route('/manifest.json')
def manifest():
    return jsonify({
        'name': get_setting('site_name', 'LUXHARI'),
        'short_name': 'LUXHARI',
        'start_url': '/',
        'display': 'standalone',
        'background_color': '#0d1723',
        'theme_color': '#0d1723',
        'icons': [{'src': url_for('public.pwa_icon'), 'sizes': '192x192', 'type': 'image/png'}]
    })


@public_bp.route('/pwa-icon.png')
def pwa_icon():
    logo = get_setting('logo')
    if logo and os.path.exists(os.path.join(current_app.config['UPLOAD_FOLDER'], logo)):
        return send_from_directory(current_app.config['UPLOAD_FOLDER'], logo)
    from PIL import Image, ImageDraw, ImageFont
    from io import BytesIO
    image = Image.new('RGB', (192, 192), '#07111c')
    draw = ImageDraw.Draw(image)
    draw.rectangle((16, 16, 176, 176), outline='#c9a45a', width=4)
    draw.text((96, 96), 'L', fill='#f2eadc', anchor='mm')
    buf = BytesIO(); image.save(buf, format='PNG'); buf.seek(0)
    return buf.read(), 200, {'Content-Type': 'image/png'}


@public_bp.route('/service-worker.js')
def service_worker():
    response = current_app.make_response(render_template('service-worker.js'))
    response.headers['Content-Type'] = 'application/javascript'
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    return response


@public_bp.route('/cart')
def cart():
    cart_items = []
    total = Decimal('0')
    raw = session.get('cart', {})
    for product_id, qty in raw.items():
        item = Product.query.get(int(product_id))
        if item and not item.archived:
            qtyd = Decimal(str(qty))
            subtotal = Decimal(str(item.price)) * qtyd
            total += subtotal
            cart_items.append({'product': item, 'quantity': qty, 'subtotal': subtotal, 'variant': session.get('cart_variants', {}).get(str(item.id), '')})
    return render_template('cart.html', cart_items=cart_items, total=total)


@public_bp.post('/cart/add/<int:product_id>')
def add_cart(product_id):
    item = Product.query.get_or_404(product_id)
    if item.custom_order:
        return redirect(url_for('public.product', product_id=item.id))
    if item.stock <= 0:
        flash('This item is currently unavailable.', 'error')
        return redirect(request.referrer or url_for('public.home'))
    cart = session.setdefault('cart', {})
    key = str(item.id)
    current = float(cart.get(key, 0))
    try:
        requested_qty = max(1, float(request.form.get('quantity') or 1))
    except (TypeError, ValueError):
        requested_qty = 1
    cart[key] = min(item.stock, current + requested_qty)
    variant = request.form.get('variant', '').strip()
    if variant:
        session.setdefault('cart_variants', {})[key] = variant[:180]
    session.modified = True
    flash(f'{item.name} added to your bag.', 'success')
    return redirect(request.referrer or url_for('public.home'))


@public_bp.post('/cart/update')
def update_cart():
    cart = session.setdefault('cart', {})
    for key, value in request.form.items():
        if key.startswith('qty_'):
            pid = key.split('_', 1)[1]
            try:
                qty = max(0, float(value))
                item = Product.query.get(int(pid))
                cart[pid] = min(qty, item.stock if item else qty)
                if cart[pid] == 0:
                    cart.pop(pid, None)
                    session.get('cart_variants', {}).pop(pid, None)
            except ValueError:
                pass
    session.modified = True
    return redirect(url_for('public.cart'))


@public_bp.get('/checkout')
def checkout():
    if not session.get('cart'):
        return redirect(url_for('public.cart'))
    return render_template('checkout.html', payment_instructions=get_setting('payment_instructions'), payment_image=get_setting('payment_image'))


@public_bp.post('/checkout')
def create_order():
    raw = session.get('cart', {})
    if not raw:
        return redirect(url_for('public.cart'))
    customer_name = request.form.get('customer_name', '').strip()
    phone = request.form.get('phone', '').strip()
    email = request.form.get('email', '').strip()
    address = request.form.get('address', '').strip()
    payment_reference = request.form.get('payment_reference', '').strip()
    if not customer_name or not phone:
        flash('Please provide your name and phone number.', 'error')
        return redirect(url_for('public.checkout'))

    order = Order(reference='LH-' + uuid.uuid4().hex[:10].upper(), customer_name=customer_name, phone=phone, email=email, address=address)
    total = 0.0
    for pid, qty in raw.items():
        item = Product.query.get(int(pid))
        if not item or item.archived or item.stock < float(qty):
            flash(f'{item.name if item else "An item"} is no longer available in that quantity.', 'error')
            return redirect(url_for('public.cart'))
        total += item.price * float(qty)
        variant = session.get('cart_variants', {}).get(str(item.id), '')
        order.items.append(OrderItem(product_id=item.id, product_name=item.name, price=item.price, quantity=float(qty), variant=variant))
        item.stock -= float(qty)
    order.total = total
    order.payment_reference = payment_reference
    order.payment_status = 'Payment initiated' if payment_reference else 'Pending'
    order.order_status = 'Payment initiated' if payment_reference else 'Pending'
    db.session.add(order)
    db.session.commit()
    session['cart'] = {}
    session['cart_variants'] = {}
    session['last_order_ref'] = order.reference
    return redirect(url_for('public.receipt', reference=order.reference))


@public_bp.route('/receipt/<reference>')
def receipt(reference):
    order = Order.query.filter_by(reference=reference).first_or_404()
    return render_template('receipt.html', order=order)


@public_bp.route('/track', methods=['GET', 'POST'])
def track():
    order = None
    searched = False
    if request.method == 'POST':
        searched = True
        ref = request.form.get('reference', '').strip().upper()
        phone = request.form.get('phone', '').strip()
        order = Order.query.filter_by(reference=ref, phone=phone).first()
    return render_template('track.html', order=order, searched=searched)


@public_bp.get('/interests')
def interests():
    return render_template('interests.html')


@public_bp.get('/about')
def about():
    return render_template('about.html')


@public_bp.get('/website-studio')
def website_studio():
    return render_template(
        'website_studio.html',
        page_title='Website Design & Development in Kenya | LUXHARI Digital Studio',
        page_description='Explore considered website design and development in Kenya: business websites, online stores, school and institution platforms, directories, marketplaces and custom web applications.',
        page_keywords='website design Kenya, website development Kenya, website designers Nairobi, web development Nairobi, ecommerce website Kenya, online shop development, school website Kenya, directory website development, custom web application Kenya',
    )


@admin_bp.after_request
def admin_no_cache(response):
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    return response


@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    configured_username = os.environ.get('USER_NAME', 'admin')
    configured_password = os.environ.get('USER_PASSWORD', 'change-this-password')

    def clean_env_value(value):
        value = (value or '').strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'\"', "'"}:
            value = value[1:-1].strip()
        return value

    configured_username = clean_env_value(configured_username)
    configured_password = clean_env_value(configured_password)
    if request.method == 'POST':
        username = clean_env_value(request.form.get('username', ''))
        password = clean_env_value(request.form.get('password', ''))
        username_ok = hmac.compare_digest(username, configured_username)
        password_ok = hmac.compare_digest(password, configured_password)
        # USER_NAME/USER_PASSWORD are authoritative. The aliases are only a compatibility
        # safety net for old Render services that may still carry USERNAME/PASSWORD.
        if not (username_ok and password_ok):
            legacy_username = os.environ.get('USERNAME')
            legacy_password = os.environ.get('PASSWORD')
            if legacy_username and legacy_password:
                username_ok = hmac.compare_digest(username, clean_env_value(legacy_username))
                password_ok = hmac.compare_digest(password, clean_env_value(legacy_password))
        if username_ok and password_ok:
            session.clear()
            session.permanent = True
            session['admin_logged_in'] = True
            session['admin_user'] = configured_username
            return redirect(request.args.get('next') or url_for('admin.dashboard'))
        flash('The admin login did not match USER_NAME / USER_PASSWORD. Check the Render values exactly, then try again.', 'error')
    return render_template('admin/login.html')


@public_bp.route('/pulse_receiver', methods=['POST', 'GET'])
def pulse_receiver():
    # Compatibility endpoint for harmless external uptime/pulse checks.
    return ('', 204)


@admin_bp.get('/logout')
def logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('public.home'))


@admin_bp.get('/presentation-studio')
@admin_required
def presentation_studio():
    enabled = get_setting('screen_recorder_enabled', '1') == '1'
    return render_template('admin/presentation_studio.html', recorder_enabled=enabled)


@admin_bp.post('/presentation-studio/access')
@admin_required
def update_recorder_access():
    enabled = request.form.get('enabled') == '1'
    setting = Setting.query.filter_by(key='screen_recorder_enabled').first()
    if setting is None:
        setting = Setting(key='screen_recorder_enabled', value='1' if enabled else '0')
        db.session.add(setting)
    else:
        setting.value = '1' if enabled else '0'
    db.session.commit()
    flash('Screen recording access enabled.' if enabled else 'Screen recording access disabled.', 'success')
    return redirect(url_for('admin.presentation_studio'))


@admin_bp.get('/recorder')
@admin_required
def recorder():
    if get_setting('screen_recorder_enabled', '1') != '1':
        flash('The Presentation & Screen Recording Studio is currently disabled.', 'error')
        return redirect(url_for('admin.presentation_studio'))
    return render_template('admin/recorder.html')


@admin_bp.get('/')
@admin_required
def dashboard():
    from sqlalchemy import func
    stats = {
        'orders': Order.query.count(),
        'sales': db.session.query(func.coalesce(func.sum(Order.total), 0)).filter(Order.payment_status == 'Paid').scalar() or 0,
        'products': Product.query.filter_by(archived=False).count(),
        'loved': db.session.query(func.coalesce(func.sum(Product.loves), 0)).scalar() or 0,
        'visitors_today': SiteVisit.query.filter_by(visit_date=__import__('datetime').date.today().isoformat()).count(),
        'visitors_total': SiteVisit.query.count(),
        'active_ads': Advert.query.filter_by(active=True).count(),
        'new_messages': CustomerMessage.query.filter_by(status='New').count(),
        'website_leads': WebsiteLead.query.count(),
    }
    recent = Order.query.order_by(Order.created_at.desc()).limit(8).all()
    low_stock = Product.query.filter(Product.archived.is_(False), Product.stock <= 3).order_by(Product.stock.asc()).limit(8).all()
    return render_template('admin/dashboard.html', stats=stats, recent=recent, low_stock=low_stock)


@admin_bp.get('/products')
@admin_required
def products():
    query = Product.query
    search = request.args.get('q', '').strip()
    category = request.args.get('category', '').strip()
    state = request.args.get('state', 'all').strip()
    if search:
        query = query.filter(Product.name.ilike(f'%{search}%'))
    if category in CATEGORIES:
        query = query.filter_by(category=category)
    if state == 'active':
        query = query.filter_by(archived=False)
    elif state == 'archived':
        query = query.filter_by(archived=True)
    items = query.order_by(Product.created_at.desc(), Product.id.desc()).all()
    review_count = Product.query.filter(Product.archived.is_(False)).filter((Product.image.is_(None)) | (Product.image == '') | (Product.price <= 0) | Product.custom_order.is_(True)).count()
    return render_template('admin/products.html', products=items, categories=CATEGORIES, search=search, selected_category=category, state=state, review_count=review_count)


@admin_bp.route('/products/new', methods=['GET', 'POST'])
@admin_required
def new_product():
    if request.method == 'POST':
        image = save_upload(request.files.get('image'), 'product') or request.form.get('external_image', '').strip()
        item = Product(name=request.form.get('name', '').strip(), category=request.form.get('category', 'Clothing'), product_type=request.form.get('product_type', 'Product'), description=request.form.get('description', '').strip(), price=float(request.form.get('price') or 0), unit_label=request.form.get('unit_label', 'item'), stock=float(request.form.get('stock') or 0), sizes=request.form.get('sizes', '').strip(), colors=request.form.get('colors', '').strip(), image=image, featured=bool(request.form.get('featured')), custom_order=bool(request.form.get('custom_order')))
        if not item.name:
            flash('Product name is required.', 'error')
            return render_template('admin/product_form.html', product=None, categories=CATEGORIES)
        db.session.add(item); db.session.commit()
        flash('Product created.', 'success')
        return redirect(url_for('admin.products'))
    return render_template('admin/product_form.html', product=None, categories=CATEGORIES)


@admin_bp.route('/products/<int:product_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_product(product_id):
    item = Product.query.get_or_404(product_id)
    if request.method == 'POST':
        new_image = save_upload(request.files.get('image'), 'product')
        item.name = request.form.get('name', item.name).strip()
        item.category = request.form.get('category', item.category)
        item.product_type = request.form.get('product_type', item.product_type)
        item.description = request.form.get('description', '').strip()
        item.price = float(request.form.get('price') or 0)
        item.unit_label = request.form.get('unit_label', 'item').strip()
        item.stock = float(request.form.get('stock') or 0)
        item.sizes = request.form.get('sizes', '').strip()
        item.colors = request.form.get('colors', '').strip()
        item.external_image = request.form.get('external_image', '').strip()
        if new_image: item.image = new_image
        elif item.external_image: item.image = item.external_image
        item.featured = bool(request.form.get('featured'))
        item.custom_order = bool(request.form.get('custom_order'))
        db.session.commit()
        flash('Product updated.', 'success')
        return redirect(url_for('admin.products'))
    return render_template('admin/product_form.html', product=item, categories=CATEGORIES)


@admin_bp.post('/products/<int:product_id>/archive')
@admin_required
def archive_product(product_id):
    item = Product.query.get_or_404(product_id)
    item.archived = not item.archived
    db.session.commit()
    flash('Product visibility updated.', 'success')
    return redirect(url_for('admin.products'))


@admin_bp.post('/products/<int:product_id>/delete')
@admin_required
def delete_product(product_id):
    item = Product.query.get_or_404(product_id)
    # Orders retain their original product name and price snapshots; remove only the live FK.
    OrderItem.query.filter_by(product_id=item.id).update({'product_id': None}, synchronize_session=False)
    db.session.delete(item)
    db.session.commit()
    flash('Product permanently deleted. Historical order lines were preserved.', 'success')
    return redirect(url_for('admin.products'))


@admin_bp.post('/products/<int:product_id>/love')
@admin_required
def reset_loves(product_id):
    item = Product.query.get_or_404(product_id)
    item.loves = 0
    db.session.commit()
    return redirect(url_for('admin.products'))


@admin_bp.get('/orders')
@admin_required
def orders():
    return render_template('admin/orders.html', orders=Order.query.order_by(Order.created_at.desc()).all(), statuses=STATUSES)


@admin_bp.post('/orders/<int:order_id>/status')
@admin_required
def update_order(order_id):
    order = Order.query.get_or_404(order_id)
    order.order_status = request.form.get('order_status', order.order_status)
    if request.form.get('payment_status') in ['Pending', 'Payment initiated', 'Paid']:
        order.payment_status = request.form.get('payment_status')
    if order.payment_status == 'Paid' and order.order_status in ['Pending', 'Payment initiated']:
        order.order_status = 'Processing'
    db.session.commit()
    flash('Order updated.', 'success')
    return redirect(url_for('admin.orders'))


@admin_bp.get('/inbox')
@admin_required
def inbox():
    messages = CustomerMessage.query.order_by(CustomerMessage.created_at.desc()).all()
    return render_template('admin/inbox.html', messages=messages)


@admin_bp.post('/inbox/<int:message_id>/reply')
@admin_required
def reply_message(message_id):
    item = CustomerMessage.query.get_or_404(message_id)
    reply = request.form.get('reply', '').strip()
    if not reply:
        flash('Write a reply before saving.', 'error')
    else:
        # Persist the reply in the existing message record; mail delivery remains an explicit action.
        item.status = 'Replied'
        if hasattr(item, 'reply'):
            item.reply = reply[:5000]
        db.session.commit()
        flash('Reply saved to the customer conversation. Send it using the email link when ready.', 'success')
    return redirect(url_for('admin.inbox'))


@admin_bp.post('/inbox/<int:message_id>/status')
@admin_required
def update_message_status(message_id):
    item = CustomerMessage.query.get_or_404(message_id)
    item.status = request.form.get('status', 'New') if request.form.get('status') in {'New', 'Read', 'Replied'} else 'New'
    db.session.commit()
    return redirect(url_for('admin.inbox'))


@admin_bp.get('/website-leads')
@admin_required
def website_leads():
    return render_template('admin/website_leads.html', leads=WebsiteLead.query.order_by(WebsiteLead.created_at.desc()).all())


@admin_bp.route('/advertising', methods=['GET', 'POST'])
@admin_required
def advertising():
    if request.method == 'POST':
        title = request.form.get('title', '').strip()
        media = request.files.get('media')
        if not title or not media or not media.filename:
            flash('Add an advert title and an image or video.', 'error')
            return redirect(url_for('admin.advertising'))
        ext = media.filename.rsplit('.', 1)[-1].lower() if '.' in media.filename else ''
        if ext not in ALLOWED_AD_EXT:
            flash('Use JPG, PNG, WEBP, MP4 or WEBM media.', 'error')
            return redirect(url_for('admin.advertising'))
        filename = f"advert-{uuid.uuid4().hex[:12]}.{ext}"
        media.save(os.path.join(current_app.config['UPLOAD_FOLDER'], secure_filename(filename)))
        ad = Advert(title=title, subtitle=request.form.get('subtitle', '').strip(), media_file=filename,
                    media_type='video' if ext in {'mp4', 'webm'} else 'image',
                    link_url=request.form.get('link_url', '').strip(), runway=bool(request.form.get('runway')),
                    transition=request.form.get('transition', 'fade') if request.form.get('transition') in {'fade','zoom','rise'} else 'fade',
                    starts_at=parse_local_datetime(request.form.get('starts_at')), ends_at=parse_local_datetime(request.form.get('ends_at')),
                    active=bool(request.form.get('active')), sort_order=request.form.get('sort_order', 0, type=int))
        db.session.add(ad); db.session.commit()
        flash('Advert added to the Luxhari screens.', 'success')
        return redirect(url_for('admin.advertising'))
    return render_template('admin/advertising.html', adverts=Advert.query.order_by(Advert.sort_order.asc(), Advert.created_at.desc()).all())


@admin_bp.post('/advertising/<int:advert_id>/update')
@admin_required
def update_advert(advert_id):
    ad = Advert.query.get_or_404(advert_id)
    ad.title = request.form.get('title', ad.title).strip() or ad.title
    ad.subtitle = request.form.get('subtitle', ad.subtitle).strip()
    ad.link_url = request.form.get('link_url', ad.link_url).strip()
    ad.runway = bool(request.form.get('runway'))
    ad.transition = request.form.get('transition', 'fade') if request.form.get('transition') in {'fade','zoom','rise'} else 'fade'
    ad.starts_at = parse_local_datetime(request.form.get('starts_at'))
    ad.ends_at = parse_local_datetime(request.form.get('ends_at'))
    ad.sort_order = request.form.get('sort_order', ad.sort_order, type=int)
    media = request.files.get('media')
    if media and media.filename:
        ext = media.filename.rsplit('.', 1)[-1].lower() if '.' in media.filename else ''
        if ext not in ALLOWED_AD_EXT:
            flash('Use JPG, PNG, WEBP, MP4 or WEBM media.', 'error')
            return redirect(url_for('admin.advertising'))
        filename = f"advert-{uuid.uuid4().hex[:12]}.{ext}"
        media.save(os.path.join(current_app.config['UPLOAD_FOLDER'], secure_filename(filename)))
        old = os.path.join(current_app.config['UPLOAD_FOLDER'], ad.media_file)
        if os.path.isfile(old):
            try: os.remove(old)
            except OSError: pass
        ad.media_file = filename
        ad.media_type = 'video' if ext in {'mp4', 'webm'} else 'image'
    db.session.commit()
    flash('Campaign updated.', 'success')
    return redirect(url_for('admin.advertising'))


@admin_bp.post('/advertising/<int:advert_id>/toggle')
@admin_required
def toggle_advert(advert_id):
    ad = Advert.query.get_or_404(advert_id); ad.active = not ad.active; db.session.commit()
    return redirect(url_for('admin.advertising'))


@admin_bp.post('/advertising/<int:advert_id>/delete')
@admin_required
def delete_advert(advert_id):
    ad = Advert.query.get_or_404(advert_id)
    try:
        path = os.path.join(current_app.config['UPLOAD_FOLDER'], ad.media_file)
        if os.path.isfile(path): os.remove(path)
    except OSError: pass
    db.session.delete(ad); db.session.commit(); flash('Advert removed.', 'success')
    return redirect(url_for('admin.advertising'))


BACKUP_MODELS = [Setting, Product, Order, OrderItem, SiteVisit, Advert, CustomerMessage, WebsiteLead]


def _backup_value(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def _backup_payload():
    tables = {}
    for model in BACKUP_MODELS:
        records = []
        for record in model.query.order_by(model.id.asc()).all():
            records.append({column.name: _backup_value(getattr(record, column.name)) for column in model.__table__.columns})
        tables[model.__tablename__] = records
    return {
        'format': 'luxhari-authority-backup',
        'version': 1,
        'created_at': datetime.utcnow().isoformat() + 'Z',
        'tables': tables,
    }


def _create_sqlite_snapshot(destination_path):
    """Create a portable SQLite copy of every table registered by this Flask app."""
    from sqlalchemy import create_engine

    if db.engine.dialect.name == 'sqlite':
        # SQLite's online backup API safely snapshots even a live database and preserves
        # all tables/indexes without copying an open database file byte-for-byte.
        source_proxy = db.engine.raw_connection()
        target = sqlite3.connect(destination_path)
        try:
            source_proxy.driver_connection.backup(target)
        finally:
            target.close()
            source_proxy.close()
        return

    # Production may use PostgreSQL. In that case, mirror every application metadata
    # table and row into SQLite so the owner still receives a genuine .sqlite backup.
    snapshot_engine = create_engine('sqlite:///' + destination_path)
    try:
        db.metadata.create_all(snapshot_engine)
        with db.engine.connect() as source, snapshot_engine.begin() as target:
            for table in db.metadata.sorted_tables:
                result = source.execute(table.select())
                while True:
                    batch = result.mappings().fetchmany(500)
                    if not batch:
                        break
                    target.execute(table.insert(), [dict(row) for row in batch])
    finally:
        snapshot_engine.dispose()


def _safe_backup_media_members(archive):
    media_members = []
    seen_paths = set()
    total_media_bytes = 0
    for info in archive.infolist():
        if info.is_dir() or not info.filename.startswith('uploads/'):
            continue
        normalized = info.filename.replace('\\', '/')
        parts = normalized.split('/')
        if any(part in {'', '.', '..'} for part in parts) or normalized.startswith('/'):
            raise ValueError('The backup contains an unsafe media path.')
        if normalized in seen_paths:
            raise ValueError('The backup contains a duplicate media path.')
        seen_paths.add(normalized)
        total_media_bytes += info.file_size
        if info.file_size > 100 * 1024 * 1024 or total_media_bytes > 500 * 1024 * 1024:
            raise ValueError('The backup contains media larger than the supported restore limit.')
        media_members.append(info)
    return media_members


def _restore_sqlite_snapshot(sqlite_path):
    """Validate a SQLite snapshot, then transactionally restore all app tables."""
    from sqlalchemy import DateTime, create_engine, inspect

    # Reject truncated, corrupt or non-SQLite uploads before touching live data.
    check = sqlite3.connect(sqlite_path)
    try:
        integrity = check.execute('PRAGMA integrity_check').fetchone()
        if not integrity or integrity[0] != 'ok':
            raise ValueError('The selected SQLite database failed its integrity check.')
    finally:
        check.close()

    source_engine = create_engine('sqlite:///' + sqlite_path)
    try:
        inspector = inspect(source_engine)
        source_tables = {name for name in inspector.get_table_names() if not name.startswith('sqlite_')}
        expected_tables = set(db.metadata.tables.keys())
        missing = expected_tables - source_tables
        unexpected = source_tables - expected_tables
        if missing:
            raise ValueError('The SQLite backup is missing application tables: ' + ', '.join(sorted(missing)))
        if unexpected:
            raise ValueError('This project version cannot safely restore unknown tables: ' + ', '.join(sorted(unexpected)))

        for table in db.metadata.sorted_tables:
            source_columns = {column['name'] for column in inspector.get_columns(table.name)}
            expected_columns = {column.name for column in table.columns}
            if source_columns != expected_columns:
                raise ValueError(f'The SQLite backup schema for {table.name} does not match this LUXHARI version.')

        source_connection = source_engine.connect()
        target_connection = db.engine.connect()
        transaction = target_connection.begin()
        try:
            ordered_tables = list(db.metadata.sorted_tables)
            for table in reversed(ordered_tables):
                target_connection.execute(table.delete())
            for table in ordered_tables:
                result = source_connection.execute(table.select())
                while True:
                    batch = result.mappings().fetchmany(500)
                    if not batch:
                        break
                    cooked_batch = []
                    for row in batch:
                        cooked = dict(row)
                        for column in table.columns:
                            value = cooked.get(column.name)
                            if (value is not None and isinstance(column.type, DateTime)
                                    and getattr(column.type, 'timezone', False) and isinstance(value, datetime)
                                    and value.tzinfo is None):
                                cooked[column.name] = value.replace(tzinfo=timezone.utc)
                        cooked_batch.append(cooked)
                    target_connection.execute(table.insert(), cooked_batch)
            if target_connection.dialect.name == 'postgresql':
                for table in ordered_tables:
                    if 'id' in table.columns:
                        table_name = table.name
                        statement = (
                            "SELECT setval(pg_get_serial_sequence('" + table_name + "', 'id'), "
                            "COALESCE((SELECT MAX(id) FROM " + table_name + "), 1), true)"
                        )
                        target_connection.exec_driver_sql(statement)
            transaction.commit()
        except Exception:
            transaction.rollback()
            raise
        finally:
            source_connection.close()
            target_connection.close()
    finally:
        source_engine.dispose()


@admin_bp.get('/backups/sqlite/download')
@admin_required
def download_sqlite_backup():
    with tempfile.TemporaryDirectory(prefix='luxhari-sqlite-backup-') as workdir:
        sqlite_path = os.path.join(workdir, 'database.sqlite')
        _create_sqlite_snapshot(sqlite_path)
        archive = BytesIO()
        upload_root = os.path.realpath(current_app.config['UPLOAD_FOLDER'])
        with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=3) as zf:
            zf.write(sqlite_path, 'database.sqlite')
            manifest = {
                'format': 'luxhari-sqlite-full-backup',
                'version': 1,
                'created_at': datetime.utcnow().isoformat() + 'Z',
                'database_file': 'database.sqlite',
                'tables': list(db.metadata.tables.keys()),
                'includes_uploads': True,
            }
            zf.writestr('BACKUP-MANIFEST.json', json.dumps(manifest, ensure_ascii=False, indent=2))
            for root, _dirs, files in os.walk(upload_root):
                for filename in files:
                    full_path = os.path.join(root, filename)
                    resolved = os.path.realpath(full_path)
                    if os.path.commonpath([upload_root, resolved]) != upload_root or not os.path.isfile(resolved):
                        continue
                    relative = os.path.relpath(resolved, upload_root).replace(os.sep, '/')
                    if relative.startswith('../') or relative.startswith('/'):
                        continue
                    zf.write(resolved, 'uploads/' + relative)
        archive.seek(0)
        stamp = datetime.utcnow().strftime('%Y%m%d-%H%M%S')
        return current_app.response_class(
            archive.getvalue(),
            mimetype='application/zip',
            headers={
                'Content-Disposition': f'attachment; filename="luxhari-full-sqlite-backup-{stamp}.zip"',
                'Cache-Control': 'no-store',
            },
        )


@admin_bp.post('/backups/sqlite/restore')
@admin_required
def restore_sqlite_backup():
    upload = request.files.get('sqlite_backup_file')
    if not upload or not upload.filename:
        flash('Choose a SQLite backup ZIP or .sqlite file first.', 'error')
        return redirect(url_for('admin.backups'))
    if request.form.get('confirm_text', '').strip() != 'RESTORE':
        flash('For safety, type RESTORE exactly before replacing the current database records.', 'error')
        return redirect(url_for('admin.backups'))

    try:
        if request.content_length and request.content_length > 500 * 1024 * 1024:
            raise ValueError('The backup exceeds the 500 MB restore limit.')
        with tempfile.TemporaryDirectory(prefix='luxhari-sqlite-restore-') as workdir:
            sqlite_path = os.path.join(workdir, 'database.sqlite')
            archive_path = os.path.join(workdir, 'uploaded-backup.zip')
            staging_root = os.path.realpath(os.path.join(workdir, 'staged-uploads'))
            staged_media = []
            filename = upload.filename.lower()
            is_standalone_sqlite = filename.endswith(('.sqlite', '.sqlite3', '.db'))

            if is_standalone_sqlite:
                with open(sqlite_path, 'wb') as target:
                    shutil.copyfileobj(upload.stream, target)
            else:
                with open(archive_path, 'wb') as target:
                    shutil.copyfileobj(upload.stream, target)
                try:
                    with zipfile.ZipFile(archive_path, 'r') as archive:
                        db_members = [info for info in archive.infolist() if info.filename == 'database.sqlite' and not info.is_dir()]
                        if len(db_members) != 1:
                            raise ValueError('The ZIP must contain exactly one database.sqlite file.')
                        if db_members[0].file_size > 500 * 1024 * 1024:
                            raise ValueError('The SQLite database exceeds the supported restore limit.')
                        media_members = _safe_backup_media_members(archive)
                        total_uncompressed = db_members[0].file_size + sum(info.file_size for info in media_members)
                        if total_uncompressed > 500 * 1024 * 1024:
                            raise ValueError('The combined database and uploaded media exceed the 500 MB restore limit.')
                        with archive.open(db_members[0]) as source, open(sqlite_path, 'wb') as target:
                            shutil.copyfileobj(source, target)

                        # Stage and fully read every media file before touching live records.
                        upload_root = os.path.realpath(current_app.config['UPLOAD_FOLDER'])
                        for info in media_members:
                            relative = info.filename[len('uploads/'):]
                            staged_path = os.path.realpath(os.path.join(staging_root, *relative.split('/')))
                            destination = os.path.realpath(os.path.join(upload_root, *relative.split('/')))
                            if (os.path.commonpath([staging_root, staged_path]) != staging_root
                                    or os.path.commonpath([upload_root, destination]) != upload_root):
                                raise ValueError('A media file resolved outside the uploads directory.')
                            os.makedirs(os.path.dirname(staged_path), exist_ok=True)
                            with archive.open(info) as source, open(staged_path, 'wb') as target:
                                shutil.copyfileobj(source, target)
                            staged_media.append((staged_path, destination))
                except zipfile.BadZipFile:
                    raise ValueError('Choose a valid LUXHARI SQLite backup ZIP or SQLite database file.')

            # Validate the complete database before it can replace live records.
            _restore_sqlite_snapshot(sqlite_path)

            # Restore media additively; paths absent from the archive are left untouched.
            for staged_path, destination in staged_media:
                os.makedirs(os.path.dirname(destination), exist_ok=True)
                shutil.copyfile(staged_path, destination)

            if is_standalone_sqlite:
                flash('SQLite database restored. Uploaded files were not part of this standalone .sqlite file.', 'success')
            else:
                flash('Full SQLite backup restored, including database records and backed-up uploads. Other existing uploads were kept.', 'success')
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception('LUXHARI SQLite backup restore failed')
        flash(f'SQLite restore failed: {exc}', 'error')
    return redirect(url_for('admin.backups'))


@admin_bp.get('/backups')
@admin_required
def backups():
    counts = {model.__tablename__: model.query.count() for model in BACKUP_MODELS}
    upload_count = 0
    upload_root = current_app.config['UPLOAD_FOLDER']
    for _root, _dirs, files in os.walk(upload_root):
        upload_count += len(files)
    return render_template('admin/backups.html', counts=counts, upload_count=upload_count)


@admin_bp.get('/backups/download')
@admin_required
def download_backup():
    payload = _backup_payload()
    archive = BytesIO()
    upload_root = os.path.realpath(current_app.config['UPLOAD_FOLDER'])
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr('database.json', json.dumps(payload, ensure_ascii=False, separators=(',', ':')))
        zf.writestr('BACKUP-INFO.txt', 'LUXHARI Authority backup. Contains database records and uploaded media files. Keep this file private.\n')
        for root, _dirs, files in os.walk(upload_root):
            for filename in files:
                full_path = os.path.join(root, filename)
                relative = os.path.relpath(full_path, upload_root).replace(os.sep, '/')
                if relative.startswith('../') or relative.startswith('/'):
                    continue
                zf.write(full_path, 'uploads/' + relative)
    archive.seek(0)
    stamp = datetime.utcnow().strftime('%Y%m%d-%H%M%S')
    return current_app.response_class(
        archive.getvalue(),
        mimetype='application/zip',
        headers={'Content-Disposition': f'attachment; filename="luxhari-authority-backup-{stamp}.zip"', 'Cache-Control': 'no-store'},
    )


@admin_bp.post('/backups/restore')
@admin_required
def restore_backup():
    upload = request.files.get('backup_file')
    if not upload or not upload.filename:
        flash('Choose a LUXHARI backup ZIP first.', 'error')
        return redirect(url_for('admin.backups'))
    if request.form.get('confirm_text', '').strip() != 'RESTORE':
        flash('For safety, type RESTORE exactly before replacing current catalogue and customer records.', 'error')
        return redirect(url_for('admin.backups'))

    try:
        if request.content_length and request.content_length > 500 * 1024 * 1024:
            raise ValueError('The backup exceeds the 500 MB restore limit.')
        archive = zipfile.ZipFile(upload.stream, 'r')
        if 'database.json' not in archive.namelist():
            raise ValueError('This ZIP does not contain a LUXHARI database.json backup.')
        payload = json.loads(archive.read('database.json').decode('utf-8'))
        if payload.get('format') != 'luxhari-authority-backup' or payload.get('version') != 1:
            raise ValueError('Unsupported backup format or version.')
        expected = {model.__tablename__ for model in BACKUP_MODELS}
        tables = payload.get('tables')
        if not isinstance(tables, dict) or not expected.issubset(set(tables.keys())):
            raise ValueError('The backup is missing one or more required LUXHARI tables.')

        # Validate upload paths before touching the database. Only the uploads/ subtree is accepted.
        media_members = []
        total_media_bytes = 0
        for info in archive.infolist():
            if info.is_dir() or not info.filename.startswith('uploads/'):
                continue
            normalized = info.filename.replace('\\', '/')
            parts = normalized.split('/')
            if any(part in {'', '.', '..'} for part in parts) or normalized.startswith('/'):
                raise ValueError('The backup contains an unsafe media path.')
            # Guard against ZIP bombs and media payloads larger than the accepted backup size.
            total_media_bytes += info.file_size
            if info.file_size > 100 * 1024 * 1024 or total_media_bytes > 500 * 1024 * 1024:
                raise ValueError('The backup contains media larger than the supported restore limit.')
            media_members.append(info)

        from sqlalchemy import Date, DateTime
        insert_data = {}
        for model in BACKUP_MODELS:
            table = model.__table__
            rows = tables.get(table.name, [])
            if not isinstance(rows, list):
                raise ValueError(f'Invalid table data for {table.name}.')
            allowed = {column.name for column in table.columns}
            cooked = []
            for row in rows:
                if not isinstance(row, dict) or not set(row.keys()).issubset(allowed):
                    raise ValueError(f'Invalid record data in {table.name}.')
                clean = dict(row)
                for column in table.columns:
                    value = clean.get(column.name)
                    if value is None:
                        continue
                    if isinstance(column.type, DateTime) and isinstance(value, str):
                        clean[column.name] = datetime.fromisoformat(value.replace('Z', '+00:00'))
                    elif isinstance(column.type, Date) and isinstance(value, str):
                        clean[column.name] = date.fromisoformat(value)
                cooked.append(clean)
            insert_data[table.name] = cooked

        # Restore transactionally. Existing product and order data is replaced only after
        # the owner explicitly selected a backup and typed RESTORE above.
        connection = db.engine.connect()
        transaction = connection.begin()
        try:
            for model in reversed(BACKUP_MODELS):
                connection.execute(model.__table__.delete())
            for model in BACKUP_MODELS:
                rows = insert_data[model.__tablename__]
                if rows:
                    connection.execute(model.__table__.insert(), rows)
            if connection.dialect.name == 'postgresql':
                for model in BACKUP_MODELS:
                    if 'id' in model.__table__.columns:
                        table_name = model.__tablename__
                        statement = (
                            "SELECT setval(pg_get_serial_sequence('" + table_name + "', 'id'), "
                            "COALESCE((SELECT MAX(id) FROM " + table_name + "), 1), true)"
                        )
                        connection.exec_driver_sql(statement)
            transaction.commit()
        except Exception:
            transaction.rollback()
            raise
        finally:
            connection.close()

        # Media is additive: restore files without deleting newer uploads not present in the backup.
        upload_root = os.path.realpath(current_app.config['UPLOAD_FOLDER'])
        for info in media_members:
            relative = info.filename[len('uploads/'):]
            destination = os.path.realpath(os.path.join(upload_root, *relative.split('/')))
            if os.path.commonpath([upload_root, destination]) != upload_root:
                raise ValueError('A media file resolved outside the uploads directory.')
            os.makedirs(os.path.dirname(destination), exist_ok=True)
            with archive.open(info) as source, open(destination, 'wb') as target:
                shutil.copyfileobj(source, target)

        flash('Backup restored. Database records were replaced and backed-up media was restored; existing extra uploads were kept.', 'success')
    except Exception as exc:
        db.session.rollback()
        current_app.logger.exception('LUXHARI backup restore failed')
        flash(f'Restore failed: {exc}', 'error')
    return redirect(url_for('admin.backups'))


@admin_bp.route('/settings', methods=['GET', 'POST'])
@admin_required
def settings():
    settings = {s.key: s.value for s in Setting.query.all()}
    if request.method == 'POST':
        keys = ['site_name', 'tagline', 'business_phone', 'whatsapp', 'contact_email', 'delivery_text', 'payment_instructions']
        for key in keys:
            val = request.form.get(key, '').strip()
            row = Setting.query.filter_by(key=key).first()
            row.value = val
        enabled = request.form.getlist('categories_enabled')
        Setting.query.filter_by(key='categories_enabled').first().value = ','.join(enabled)
        logo = save_upload(request.files.get('logo'), 'logo')
        payment_image = save_upload(request.files.get('payment_image'), 'payment')
        if logo: Setting.query.filter_by(key='logo').first().value = logo
        if payment_image: Setting.query.filter_by(key='payment_image').first().value = payment_image
        db.session.commit()
        flash('LUXHARI settings saved.', 'success')
        return redirect(url_for('admin.settings'))
    return render_template('admin/settings.html', settings=settings, categories=CATEGORIES)


@public_bp.post('/api/love/<int:product_id>')
def love(product_id):
    item = Product.query.get_or_404(product_id)
    item.loves += 1
    db.session.commit()
    return jsonify({'loves': item.loves})
