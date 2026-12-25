import os
import uuid
import hmac
from functools import wraps
from decimal import Decimal
from flask import Blueprint, current_app, render_template, request, redirect, url_for, session, flash, send_from_directory, abort, jsonify, Response
from werkzeug.utils import secure_filename
from . import db
from .models import Product, Order, OrderItem, Setting, SiteVisit, Advert, CustomerMessage, WebsiteLead

public_bp = Blueprint('public', __name__)
admin_bp = Blueprint('admin', __name__)

CATEGORIES = ['School Uniforms', 'Suits & Tailoring', 'Beauty & Care', 'Clothing', 'Brands / Collections', 'Materials', 'On Model', 'Home & Living', 'Accessories', 'Inspiration']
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
    if selected and selected in CATEGORIES and selected != 'Inspiration' and selected in enabled:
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
    return render_template('home.html', products=pagination.items, pagination=pagination, categories=CATEGORIES, selected=selected, ads=ads, hero_ads=hero_ads, hero_video_urls=hero_video_urls, uniforms=uniforms)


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
    urls = [url_for('public.home', _external=True), url_for('public.about', _external=True)]
    urls += [url_for('public.product', product_id=item.id, _external=True) for item in Product.query.filter_by(archived=False).filter(Product.price > 0, Product.image.isnot(None), Product.image != '').all()]
    xml = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    for address in urls:
        xml += '<url><loc>' + address.replace('&', '&amp;') + '</loc></url>'
    xml += '</urlset>'
    return Response(xml, mimetype='application/xml')


@public_bp.route('/product/<int:product_id>')
def product(product_id):
    item = Product.query.get_or_404(product_id)
    if item.archived or item.price <= 0 or not item.image:
        abort(404)
    related = Product.query.filter(Product.category == item.category, Product.id != item.id, Product.archived.is_(False)).order_by(Product.created_at.desc()).limit(4).all()
    return render_template('product.html', product=item, related=related)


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
    items = Product.query.order_by(Product.created_at.desc()).all()
    return render_template('admin/products.html', products=items, categories=CATEGORIES)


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
