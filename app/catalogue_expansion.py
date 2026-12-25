"""Expanded LUXHARI catalogue taxonomy, curated category photography and safe seed data.

All added listings are enquiry-first suggestions, not claims of verified stock. The owner
can edit prices, images, variants and availability in Authority before accepting orders.
"""
from . import db
from .models import Product, Setting


def pexels(photo_id: int, width: int = 900) -> str:
    return f"https://images.pexels.com/photos/{photo_id}/pexels-photo-{photo_id}.jpeg?auto=compress&cs=tinysrgb&w={width}"


CATEGORIES = [
    'School Uniforms', 'School Uniform Materials', "Women's Fashion", "Men's Fashion",
    'Wedding & Occasion', 'Suits & Tailoring', 'Clothing', 'Brands / Collections',
    'Materials', 'Home & Living', 'Carpets & Rugs', 'Curtains & Blinds', 'Accessories',
    'Watches & Jewellery', 'Bags & Accessories', 'Footwear', 'Beauty & Care', 'On Model',
    'Inspiration',
]

# Category tiles in the mobile/desktop drawer. Pexels pages for the selected portraits and
# still-life photographs identify them as free stock photos; images remain replaceable in Authority.
CATEGORY_PRESENTATION = [
    {'name': 'School Uniforms', 'label': 'Uniform Atelier', 'note': 'Schoolwear, sets & essentials', 'image': pexels(31118299, 560), 'alt': 'African schoolgirl in a school uniform'},
    {'name': 'School Uniform Materials', 'label': 'Uniform Materials', 'note': 'Shirting, suiting & trims', 'image': pexels(36214622, 560), 'alt': 'Textured fabric rolls in a tailor atelier'},
    {'name': "Women's Fashion", 'label': 'Women', 'note': 'Contemporary Black fashion', 'image': pexels(31649556, 560), 'alt': 'Nigerian fashion model in an elegant black outfit'},
    {'name': "Men's Fashion", 'label': 'Men', 'note': 'Modern menswear & occasion', 'image': pexels(37263581, 560), 'alt': 'Black man in a formal tuxedo'},
    {'name': 'Wedding & Occasion', 'label': 'Wedding & Occasion', 'note': 'Bridal, groom & celebration', 'image': pexels(19229117, 560), 'alt': 'Black bride in a detailed wedding gown'},
    {'name': 'Suits & Tailoring', 'label': 'Tailoring', 'note': 'Sharp cuts & considered fit', 'image': pexels(35689789, 560), 'alt': 'Black male model in a tailored suit'},
    {'name': 'Clothing', 'label': 'Clothing', 'note': 'Dresses, separates & layers', 'image': pexels(33347574, 560), 'alt': 'Black fashion model in a leather look'},
    {'name': 'Brands / Collections', 'label': 'Collections', 'note': 'Curated edits & signatures', 'image': pexels(40469241, 560), 'alt': 'Black women in elegant statement gowns'},
    {'name': 'Materials', 'label': 'Fabrics', 'note': 'Texture, colour & composition', 'image': pexels(34375574, 560), 'alt': 'Colourful fabric rolls in a textile shop'},
    {'name': 'Home & Living', 'label': 'Home & Living', 'note': 'Soft furnishings & details', 'image': pexels(36203094, 560), 'alt': 'Layered carpet and cushions in a refined interior'},
    {'name': 'Carpets & Rugs', 'label': 'Carpets & Rugs', 'note': 'Floor pieces & runners', 'image': pexels(39851565, 560), 'alt': 'Elegant carpet in a grand room'},
    {'name': 'Curtains & Blinds', 'label': 'Curtains & Blinds', 'note': 'Sheers, drapes & blackout', 'image': pexels(28892472, 560), 'alt': 'Elegant draped window curtains'},
    {'name': 'Accessories', 'label': 'Accessories', 'note': 'The finishing details', 'image': pexels(32409074, 560), 'alt': 'Luxury jewellery and footwear flat lay'},
    {'name': 'Watches & Jewellery', 'label': 'Watches & Jewellery', 'note': 'Timepieces & fine details', 'image': pexels(29502924, 560), 'alt': 'Gold wristwatch and jewellery flat lay'},
    {'name': 'Bags & Accessories', 'label': 'Bags & Accessories', 'note': 'Handbags, belts & eyewear', 'image': pexels(11446623, 560), 'alt': 'Leather handbag and sunglasses flat lay'},
    {'name': 'Footwear', 'label': 'Footwear', 'note': 'Shoes for work & occasion', 'image': pexels(19556446, 560), 'alt': 'Elegant gold shoes and luxury accessories'},
    {'name': 'Beauty & Care', 'label': 'Beauty & Care', 'note': 'Skin, hair & beauty essentials', 'image': pexels(34939703, 560), 'alt': 'Beauty and accessories product flat lay'},
    {'name': 'On Model', 'label': 'On Model', 'note': 'The LUXHARI editorial', 'image': pexels(9509661, 560), 'alt': 'African fashion model on a runway'},
]

CATEGORY_SEO = {
    'School Uniforms': 'Shop school uniforms in Kenya: shirts, blouses, skirts, trousers, sweaters, cardigans, blazers, ties, socks, sportswear and complete uniform sets. Enquire for school colours and sizing.',
    'School Uniform Materials': 'School uniform fabric and materials in Kenya, including shirting, trouser twill, suiting, lining, sweater yarn, trims and embroidery options.',
    "Women's Fashion": 'Discover women’s fashion in Kenya: elegant dresses, tailored separates, eveningwear, co-ords and refined everyday pieces.',
    "Men's Fashion": 'Explore men’s fashion in Kenya: shirts, trousers, knitwear, jackets, coats and modern occasion dressing.',
    'Wedding & Occasion': 'Wedding and occasionwear in Kenya, including bridal gowns, groom suits, bridesmaid dresses, traditional celebration looks and accessories.',
    'Suits & Tailoring': 'Men’s and women’s suits, bespoke tailoring, blazers and formalwear in Kenya. Enquire about measurements, fabrics and fit.',
    'Clothing': 'Shop curated fashion in Kenya, from dresses and shirts to jackets, knitwear, trousers and statement pieces.',
    'Brands / Collections': 'Explore LUXHARI signature edits, occasion collections and considered wardrobe capsules.',
    'Materials': 'Shop fabrics and textiles in Kenya, including satin, velvet, linen, cotton, lace, crepe, jacquard and suiting materials.',
    'Home & Living': 'Discover home textiles and considered interior details, including bedding, cushions, throws and soft furnishings in Kenya.',
    'Carpets & Rugs': 'Explore carpets and rugs in Kenya: area rugs, runners, bedside rugs, textured floor pieces and made-to-size options.',
    'Curtains & Blinds': 'Curtains and blinds in Kenya: sheer, blackout, linen-look, velvet drapes, curtain rails and made-to-measure options.',
    'Accessories': 'Complete your look with curated accessories, scarves, belts, jewellery, bags and finishing details.',
    'Watches & Jewellery': 'Explore watches, necklaces, bracelets, earrings, rings and jewellery gifts in Kenya.',
    'Bags & Accessories': 'Shop handbags, shoulder bags, clutches, belts, sunglasses, scarves and everyday accessories in Kenya.',
    'Footwear': 'Discover footwear in Kenya, including formal shoes, loafers, heels, flats, occasion shoes and everyday styles.',
    'Beauty & Care': 'Explore beauty and care essentials in Kenya, including skincare, haircare, body care and makeup accessories.',
    'On Model': 'See LUXHARI fashion on Black African models in refined editorial styling, with pieces available by enquiry.',
}

CATEGORY_PRODUCT_COPY = {
    'School Uniforms': 'A considered schoolwear option for a neat, coordinated look. Confirm school colours, crest, fabric, sizing and finishing with LUXHARI before ordering.',
    'School Uniform Materials': 'A fabric and finishing option for schoolwear and uniform construction. Confirm composition, shade, width, meterage and availability with LUXHARI.',
    "Women's Fashion": 'A refined wardrobe piece selected for its silhouette, finish and versatility. Confirm exact fabric, fit, size and colour availability with LUXHARI.',
    "Men's Fashion": 'A considered menswear selection with attention to proportion, fabric and finish. Confirm fit, measurements, colour and availability before ordering.',
    'Wedding & Occasion': 'An occasionwear direction for considered celebrations. Final fabric, measurements, detailing, colour and fitting arrangements are confirmed individually.',
    'Suits & Tailoring': 'A tailored piece planned around fit, proportion and finishing. Enquire with measurements, preferred cloth, lining and tailoring details for confirmation.',
    'Carpets & Rugs': 'An interior piece selected for texture, scale and atmosphere. Confirm exact dimensions, pile, colour and room suitability before ordering.',
    'Curtains & Blinds': 'A window-treatment option with made-to-measure possibilities. Confirm fabric, lining, measurements, hardware and installation requirements with LUXHARI.',
    'Materials': 'A considered textile option. Confirm composition, weight, width, colour, drape and available meterage before ordering.',
    'Home & Living': 'A considered home detail selected for texture, comfort and finish. Confirm exact dimensions, material, colour and availability before ordering.',
    'Beauty & Care': 'A beauty and care selection. Confirm brand, ingredients, size, packaging and product suitability with LUXHARI before purchase.',
    'Watches & Jewellery': 'A finishing detail for everyday and occasion styling. Confirm material, finish, dimensions, clasp and exact design before ordering.',
    'Bags & Accessories': 'A considered accessory selected to complete a wardrobe. Confirm dimensions, materials, colour and finishing details before ordering.',
    'Footwear': 'A footwear option for work, everyday and occasion dressing. Confirm size, fit, material, finish and availability before ordering.',
}

# Each tuple: name, suggested KSh price, unit, product type, sizes, colours, Pexels photo ID.
# These are owner-editable planning prices. No seeded item is represented as verified stock.
EXTENDED_CATALOG = {
    'School Uniforms': [
        ('Premium White Oxford School Shirt', 650, 'item', 'School shirt', 'Age 4–6 / 7–9 / 10–12 / 13–15 / S / M / L / XL', 'White', 31118299),
        ('Sky-Blue School Shirt', 650, 'item', 'School shirt', 'Age 4–6 / 7–9 / 10–12 / 13–15 / S / M / L / XL', 'Sky blue', 30874116),
        ('White School Blouse with Collar', 620, 'item', 'School blouse', 'Age 4–6 / 7–9 / 10–12 / 13–15 / S / M / L / XL', 'White', 30606206),
        ('Long-Sleeve School Blouse', 680, 'item', 'School blouse', 'Age 4–6 / 7–9 / 10–12 / 13–15 / S / M / L / XL', 'White / sky blue', 40612114),
        ('Navy Pleated School Skirt', 850, 'item', 'School skirt', 'Age 4–6 / 7–9 / 10–12 / 13–15 / S / M / L / XL', 'Navy', 5896948),
        ('Grey School Trousers', 850, 'item', 'School trousers', 'Age 4–6 / 7–9 / 10–12 / 13–15 / S / M / L / XL', 'Grey', 31503252),
        ('Navy School Trousers', 900, 'item', 'School trousers', 'Age 4–6 / 7–9 / 10–12 / 13–15 / S / M / L / XL', 'Navy', 31118300),
        ('Bottle-Green V-Neck Sweater', 950, 'item', 'School sweater', 'Age 4–6 / 7–9 / 10–12 / 13–15 / S / M / L / XL', 'Bottle green', 5896493),
        ('Navy School Cardigan', 1_050, 'item', 'School cardigan', 'Age 4–6 / 7–9 / 10–12 / 13–15 / S / M / L / XL', 'Navy', 35305047),
        ('Classic School Blazer', 2_400, 'item', 'School blazer', 'Age 6–8 / 9–11 / 12–14 / XS / S / M / L / XL', 'Navy / bottle green / maroon', 27546304),
        ('Striped School Tie', 350, 'item', 'School tie', 'Child / adult', 'School colours on request', 19348206),
        ('Ribbed School Socks', 200, 'pair', 'School socks', 'S / M / L', 'White / grey / navy / black', 11025059),
        ('School Sports Tracksuit', 1_500, 'set', 'Sportswear', 'Age 6–8 / 9–11 / 12–14 / XS / S / M / L / XL', 'Navy / royal blue / maroon', 34526422),
        ('PE T-Shirt and Shorts Set', 850, 'set', 'Sportswear', 'Age 4–6 / 7–9 / 10–12 / 13–15', 'White / school colours', 34162710),
        ('Complete Boys Uniform Set', 3_800, 'set', 'Complete uniform set', 'Age 4–6 / 7–9 / 10–12 / 13–15', 'School colours by enquiry', 34162714),
        ('Complete Girls Uniform Set', 3_900, 'set', 'Complete uniform set', 'Age 4–6 / 7–9 / 10–12 / 13–15', 'School colours by enquiry', 11105445),
        ('Kenyan Classic School Uniform Set', 3_600, 'set', 'Complete school uniform', 'Age 4–6 / 7–9 / 10–12 / 13–15', 'School colours by enquiry', 31118299),
        ('British Prep School Uniform Set', 4_800, 'set', 'Prep school uniform', 'Age 4–6 / 7–9 / 10–12 / 13–15', 'Navy / grey / burgundy', 5896948),
        ('American Campus Polo Uniform Set', 3_400, 'set', 'Campus uniform', 'Age 4–6 / 7–9 / 10–12 / 13–15', 'Navy / white / school colours', 34162710),
        ('South African Winter Uniform Set', 4_200, 'set', 'Winter school uniform', 'Age 4–6 / 7–9 / 10–12 / 13–15', 'Navy / charcoal / maroon', 35305047),
    ],
    'School Uniform Materials': [
        ('White Poly-Cotton Shirting', 520, 'metre', 'Uniform fabric', '', 'White', 3965543),
        ('Sky-Blue Shirting Poplin', 580, 'metre', 'Uniform fabric', '', 'Sky blue', 34375574),
        ('Navy Trouser Twill', 780, 'metre', 'Uniform fabric', '', 'Navy', 36226281),
        ('Grey School Trouser Twill', 760, 'metre', 'Uniform fabric', '', 'Charcoal grey', 14976545),
        ('Navy Blazer Suiting', 1_150, 'metre', 'Uniform fabric', '', 'Navy', 20531147),
        ('Bottle-Green Blazer Suiting', 1_180, 'metre', 'Uniform fabric', '', 'Bottle green', 36226275),
        ('School Skirt Check Fabric', 890, 'metre', 'Uniform fabric', '', 'Navy / grey check', 34634858),
        ('Sweater Knit Yarn', 420, '100 g', 'Uniform material', '', 'Navy / maroon / bottle green', 14976545),
        ('Blazer Lining Fabric', 380, 'metre', 'Uniform lining', '', 'Navy / black / grey', 6850490),
        ('Sportswear Jersey Fabric', 690, 'metre', 'Sportswear fabric', '', 'Navy / royal blue / maroon', 36516575),
        ('School Tie Satin', 460, 'metre', 'Uniform accessory fabric', '', 'School colours on request', 36214622),
        ('Uniform Crest Embroidery', 350, 'piece', 'Embroidery service', '', 'School colours', 3965543),
    ],
    "Women's Fashion": [
        ('Midnight Satin Evening Dress', 9_800, 'item', 'Evening dress', 'XS / S / M / L / XL', 'Midnight black', 9509661),
        ('Ivory Sculpted Column Dress', 11_500, 'item', 'Occasion dress', 'XS / S / M / L / XL', 'Ivory', 35644501),
        ('Soft Tailored Wrap Dress', 7_200, 'item', 'Day dress', 'XS / S / M / L / XL', 'Camel / navy / black', 40469233),
        ('Champagne Pleated Midi Dress', 8_900, 'item', 'Midi dress', 'XS / S / M / L / XL', 'Champagne', 40469241),
        ('Black Crepe Blazer', 8_500, 'item', 'Tailored blazer', 'S / M / L / XL', 'Black', 33347574),
        ('Ivory Silk-Feel Blouse', 4_800, 'item', 'Blouse', 'S / M / L / XL', 'Ivory / pearl', 32206714),
        ('Wide-Leg Tailored Trousers', 5_900, 'item', 'Trousers', 'XS / S / M / L / XL', 'Black / stone / navy', 35644501),
        ('Modern Linen Co-Ord Set', 9_600, 'set', 'Two-piece set', 'XS / S / M / L / XL', 'Natural / black / olive', 40537309),
        ('Emerald Occasion Gown', 18_500, 'item', 'Occasion gown', 'XS / S / M / L / XL', 'Emerald', 40469241),
        ('Structured Peplum Top', 4_600, 'item', 'Top', 'XS / S / M / L / XL', 'Black / ivory / cobalt', 31649556),
        ('Soft Knit Two-Piece Set', 8_200, 'set', 'Knitwear set', 'S / M / L / XL', 'Taupe / charcoal', 19477702),
        ('Longline Wool-Blend Coat', 16_800, 'item', 'Outerwear', 'S / M / L / XL', 'Camel / charcoal', 36040348),
    ],
    "Men's Fashion": [
        ('Midnight Navy Two-Piece Suit', 18_500, 'set', 'Menswear suit', '46 / 48 / 50 / 52 / 54 / 56', 'Midnight navy', 37263581),
        ('Charcoal Three-Piece Suit', 22_500, 'set', 'Menswear suit', '46 / 48 / 50 / 52 / 54 / 56', 'Charcoal', 15561776),
        ('Black Evening Tuxedo', 24_000, 'set', 'Tuxedo', '46 / 48 / 50 / 52 / 54 / 56', 'Black', 18642680),
        ('White Oxford Dress Shirt', 4_200, 'item', 'Dress shirt', 'S / M / L / XL / XXL', 'White', 18642678),
        ('Sky-Blue Oxford Shirt', 4_200, 'item', 'Dress shirt', 'S / M / L / XL / XXL', 'Sky blue', 27117681),
        ('Double-Breasted Blazer', 13_500, 'item', 'Blazer', '46 / 48 / 50 / 52 / 54', 'Navy / black / camel', 15227411),
        ('Tailored Wool-Blend Trousers', 6_500, 'item', 'Trousers', '30 / 32 / 34 / 36 / 38', 'Charcoal / navy', 7533323),
        ('Textured Knit Polo', 4_800, 'item', 'Knitwear', 'S / M / L / XL', 'Black / cream / olive', 26903326),
        ('Linen Resort Shirt', 4_900, 'item', 'Casual shirt', 'S / M / L / XL', 'White / sand / pale blue', 7603553),
        ('Camel Tailored Overcoat', 17_500, 'item', 'Outerwear', 'S / M / L / XL', 'Camel', 35689789),
        ('Black Leather-Feel Belt', 2_200, 'item', 'Menswear accessory', 'S / M / L / XL', 'Black / dark brown', 16199085),
        ('Formal Waistcoat', 5_800, 'item', 'Tailoring', '46 / 48 / 50 / 52 / 54', 'Black / charcoal / navy', 15561776),
    ],
    'Wedding & Occasion': [
        ('Classic Ivory Bridal Gown', 38_000, 'item', 'Bridal gown', 'Made to measure', 'Ivory / white', 19229117),
        ('Lace-Sleeve Bridal Gown', 44_000, 'item', 'Bridal gown', 'Made to measure', 'Ivory', 6645066),
        ('Traditional African Bridal Look', 29_500, 'set', 'Traditional bridalwear', 'Made to measure', 'Custom fabric / colour', 29723869),
        ('Groom Midnight Wedding Suit', 20_000, 'set', 'Wedding suit', '46 / 48 / 50 / 52 / 54 / 56', 'Midnight navy', 37263581),
        ('Classic Groom Tuxedo', 24_500, 'set', 'Wedding tuxedo', '46 / 48 / 50 / 52 / 54 / 56', 'Black', 18642680),
        ('Champagne Bridesmaid Dress', 8_900, 'item', 'Bridesmaid dress', 'XS / S / M / L / XL', 'Champagne', 40469241),
        ('Emerald Reception Gown', 17_500, 'item', 'Reception gown', 'Made to measure', 'Emerald', 33347574),
        ('African Print Celebration Set', 12_500, 'set', 'Occasionwear', 'Made to measure', 'Print selected on enquiry', 32206714),
        ('Black-Tie Evening Dress', 15_500, 'item', 'Eveningwear', 'XS / S / M / L / XL', 'Black', 9509661),
        ('Men’s Traditional Occasion Set', 16_500, 'set', 'Traditional menswear', 'Made to measure', 'Custom fabric / colour', 15227411),
        ('Flower-Girl Occasion Dress', 5_800, 'item', 'Children’s occasionwear', 'Age 2–12', 'Ivory / blush / champagne', 4171763),
        ('Bridal Veil & Hairpiece Set', 4_500, 'set', 'Bridal accessories', 'One size / custom', 'Ivory', 26791734),
    ],
    'Carpets & Rugs': [
        ('Midnight Blue Statement Area Rug', 8_900, 'item', 'Area rug', '120 × 180 cm / 160 × 230 cm', 'Midnight blue', 14973967),
        ('Ivory Textured Living Room Rug', 9_500, 'item', 'Area rug', '120 × 180 cm / 160 × 230 cm', 'Ivory', 39851565),
        ('Charcoal Shaggy Bedside Rug', 2_800, 'pair', 'Bedside rugs', '50 × 80 cm', 'Charcoal', 36203094),
        ('Persian-Inspired Classic Rug', 12_500, 'item', 'Area rug', '160 × 230 cm / 200 × 300 cm', 'Burgundy / navy', 19717894),
        ('Neutral Hallway Runner', 4_800, 'item', 'Runner rug', '60 × 180 cm / 80 × 240 cm', 'Sand / taupe', 35930285),
        ('Round Accent Rug', 4_200, 'item', 'Accent rug', '120 cm / 150 cm', 'Natural / cream', 36353016),
        ('Executive Office Carpet', 4_200, 'm²', 'Floor carpet', 'Cut to measure', 'Charcoal / navy', 8737269),
        ('Premium Carpet Tiles', 2_500, 'm²', 'Carpet tile', '50 × 50 cm tiles', 'Grey / navy / olive', 6129394),
        ('Soft Nursery Play Rug', 5_500, 'item', 'Nursery rug', '120 × 160 cm', 'Cream / soft blue', 36097179),
        ('Outdoor Balcony Rug', 3_900, 'item', 'Outdoor rug', '80 × 150 cm / 120 × 180 cm', 'Natural / charcoal', 30357693),
    ],
    'Curtains & Blinds': [
        ('Ivory Sheer Curtains', 650, 'metre', 'Sheer curtain', 'Made to measure', 'Ivory', 29927836),
        ('Premium Blackout Curtains', 1_500, 'metre', 'Blackout curtain', 'Made to measure', 'Navy / charcoal / beige', 28892472),
        ('Champagne Velvet Drapes', 2_200, 'metre', 'Velvet curtain', 'Made to measure', 'Champagne', 12106036),
        ('Linen-Look Natural Drapes', 1_600, 'metre', 'Curtain', 'Made to measure', 'Natural / stone', 6626216),
        ('Double-Layer Sheer & Blackout Set', 3_800, 'window', 'Curtain set', 'Custom window measurements', 'Ivory / taupe', 4946930),
        ('Bedroom Thermal Blackout Set', 4_500, 'window', 'Blackout curtain set', 'Custom window measurements', 'Navy / grey', 16045145),
        ('Modern Roller Blind', 2_400, 'm²', 'Roller blind', 'Made to measure', 'White / grey / sand', 36039215),
        ('Roman Blind', 3_200, 'm²', 'Roman blind', 'Made to measure', 'Linen / neutral', 15686993),
        ('Decorative Curtain Tiebacks', 1_200, 'pair', 'Curtain accessory', 'One size', 'Gold / taupe / navy', 35979770),
        ('Premium Curtain Rod Set', 2_800, 'set', 'Curtain hardware', '1.5 m / 2 m / 3 m', 'Brushed gold / black', 36586178),
        ('Sheer Window Panel', 900, 'panel', 'Sheer panel', 'Custom length', 'White / ivory', 9298743),
        ('Custom Curtain Measurement & Stitching', 1_800, 'metre', 'Curtain service', 'Made to measure', 'Fabric selected on enquiry', 17367562),
    ],
    'Materials': [
        ('Italian-Feel Black Suiting', 1_450, 'metre', 'Tailoring fabric', '', 'Black', 20531147),
        ('Champagne Bridal Satin', 1_250, 'metre', 'Occasion fabric', '', 'Champagne', 34634858),
        ('Ivory Bridal Crepe', 1_350, 'metre', 'Occasion fabric', '', 'Ivory', 36226275),
        ('Emerald Jacquard Textile', 1_550, 'metre', 'Jacquard fabric', '', 'Emerald', 34375574),
        ('Midnight Velvet Fabric', 1_600, 'metre', 'Velvet fabric', '', 'Midnight navy', 36226281),
        ('Natural Linen Blend', 1_100, 'metre', 'Linen blend', '', 'Natural / sand', 3965543),
        ('Soft Cotton Poplin', 680, 'metre', 'Cotton fabric', '', 'White / pastel shades', 14976545),
        ('Premium Floral Lace', 1_850, 'metre', 'Lace fabric', '', 'Ivory / black / champagne', 36516575),
        ('Structured Crepe Fabric', 1_050, 'metre', 'Crepe fabric', '', 'Black / navy / stone', 36214622),
        ('Textured Brocade', 1_750, 'metre', 'Brocade fabric', '', 'Gold / wine / emerald', 6850490),
    ],
    'Suits & Tailoring': [
        ('Made-to-Measure Navy Business Suit', 18_500, 'set', 'Two-piece tailored suit', 'Made to measure', 'Navy', 36040348),
        ('Black Evening Tuxedo Suit', 20_500, 'set', 'Formal tuxedo', 'Made to measure', 'Black', 7603553),
        ('Women’s Ivory Tailored Suit', 14_500, 'set', 'Ladies trouser suit', 'Made to measure', 'Ivory', 35644501),
        ('Women’s Black Power Suit', 15_500, 'set', 'Ladies trouser suit', 'Made to measure', 'Black', 33347574),
        ('Double-Breasted Blazer', 9_500, 'item', 'Tailored blazer', 'Made to measure', 'Navy / charcoal / camel', 35689789),
        ('Tailored Waistcoat', 5_800, 'item', 'Waistcoat', 'Made to measure', 'Black / navy / grey', 15227411),
        ('Wedding Morning Suit', 21_000, 'set', 'Wedding suit', 'Made to measure', 'Black / midnight / ivory', 37263581),
        ('Linen Summer Suit', 16_500, 'set', 'Linen suit', 'Made to measure', 'Sand / stone / navy', 18642680),
    ],
    'Home & Living': [
        ('Ivory Hotel-Style Duvet Set', 6_800, 'set', 'Bedding set', 'Single / double / queen / king', 'Ivory', 33312398),
        ('Charcoal Woven Throw', 2_800, 'item', 'Throw', '130 × 170 cm', 'Charcoal', 33326583),
        ('Sandstone Cushion Pair', 2_400, 'pair', 'Cushions', '45 × 45 cm', 'Sand / ivory', 5864643),
        ('Midnight Velvet Cushion Pair', 2_900, 'pair', 'Cushions', '45 × 45 cm', 'Midnight navy', 8210494),
        ('Natural Linen Table Runner', 1_900, 'item', 'Table linen', 'Made to size', 'Natural', 8673107),
        ('Quilted Bed Cover', 5_500, 'item', 'Bed cover', 'Single / double / queen / king', 'Stone / navy / ivory', 90317),
        ('Soft Cotton Bed Sheet Set', 3_800, 'set', 'Bed linen', 'Single / double / queen / king', 'White / grey / taupe', 10060915),
        ('Woven Decorative Basket', 2_200, 'item', 'Home accessory', 'Small / medium / large', 'Natural', 11701116),
        ('Textured Table Cloth', 2_600, 'item', 'Table linen', '4 / 6 / 8 seater', 'Ivory / stone', 262048),
        ('Luxury Guest Towel Set', 2_400, 'set', 'Bath linen', '4-piece / 6-piece', 'White / grey / taupe', 36586178),
    ],
    'Beauty & Care': [
        ('Shea & Cocoa Body Butter', 1_250, 'item', 'Body care', '250 ml', 'Original', 34939703),
        ('Gentle Daily Face Cleanser', 1_450, 'item', 'Skincare', '150 ml', 'All skin types', 34939702),
        ('Hydrating Body Lotion', 1_350, 'item', 'Body care', '250 ml / 500 ml', 'Fragrance options', 34939751),
        ('Nourishing Hair Oil Blend', 1_100, 'item', 'Hair care', '100 ml', 'For textured hair', 34939690),
        ('Satin Edge Scarf', 750, 'item', 'Hair accessory', 'One size', 'Black / champagne / ivory', 7797734),
        ('Neutral Makeup Brush Set', 2_200, 'set', 'Makeup tools', '12-piece', 'Nude / black', 13779258),
        ('Soft Glam Makeup Palette', 2_600, 'item', 'Makeup', 'Palette', 'Warm neutrals', 2566853),
        ('Beauty Essentials Gift Set', 4_500, 'set', 'Beauty gift set', 'Curated set', 'By enquiry', 11935647),
    ],
    'Watches & Jewellery': [
        ('Gold-Tone Classic Wristwatch', 4_800, 'item', 'Wristwatch', 'Adjustable strap', 'Gold / black', 29502924),
        ('Silver Mesh Dress Watch', 5_200, 'item', 'Wristwatch', 'Adjustable strap', 'Silver', 29502923),
        ('Minimal Black Dial Watch', 4_500, 'item', 'Wristwatch', 'Adjustable strap', 'Black / gold', 29503018),
        ('Pearl Drop Earrings', 1_800, 'pair', 'Earrings', 'One size', 'Pearl / gold-tone', 36160929),
        ('Sculpted Gold Hoop Earrings', 1_500, 'pair', 'Earrings', 'Small / medium / large', 'Gold-tone', 12155985),
        ('Fine Pendant Necklace', 2_400, 'item', 'Necklace', 'Adjustable chain', 'Gold-tone / silver-tone', 36536669),
        ('Layered Chain Necklace', 2_800, 'item', 'Necklace', 'Adjustable chain', 'Gold-tone', 14111400),
        ('Classic Tennis Bracelet', 3_200, 'item', 'Bracelet', 'Adjustable', 'Gold-tone / silver-tone', 23859410),
        ('Polished Cuff Bracelet', 2_200, 'item', 'Bracelet', 'S / M / L', 'Gold-tone', 9888084),
        ('Minimal Signet Ring', 1_900, 'item', 'Ring', 'Size 6–10', 'Gold-tone / silver-tone', 34833638),
        ('Pearl Jewellery Gift Set', 4_500, 'set', 'Jewellery set', 'One size', 'Pearl / gold-tone', 16199085),
        ('Statement Gemstone Ring', 2_900, 'item', 'Ring', 'Size 6–10', 'Emerald / amber / clear', 16151424),
        ('Classic Men’s Dress Watch', 6_500, 'item', 'Wristwatch', 'Adjustable strap', 'Silver / navy', 26791734),
        ('Bridal Jewellery Set', 5_800, 'set', 'Bridal jewellery', 'One size', 'Pearl / crystal', 34833638),
    ],
    'Bags & Accessories': [
        ('Structured Black Top-Handle Bag', 5_800, 'item', 'Handbag', 'One size', 'Black', 11446623),
        ('Classic Tan Shoulder Bag', 4_900, 'item', 'Handbag', 'One size', 'Tan', 31666148),
        ('Minimal Crossbody Bag', 3_800, 'item', 'Crossbody bag', 'One size', 'Black / tan / cream', 28086429),
        ('Champagne Evening Clutch', 3_200, 'item', 'Clutch bag', 'One size', 'Champagne', 33471443),
        ('Soft Leather-Feel Tote', 4_500, 'item', 'Tote bag', 'One size', 'Black / camel', 34027231),
        ('Classic Leather-Feel Belt', 1_800, 'item', 'Belt', 'S / M / L / XL', 'Black / brown', 4452380),
        ('Silk-Feel Champagne Scarf', 2_200, 'item', 'Scarf', 'One size', 'Champagne', 167703),
        ('Midnight Printed Scarf', 2_200, 'item', 'Scarf', 'One size', 'Navy / black', 32409074),
        ('Polished Black Sunglasses', 2_400, 'item', 'Eyewear', 'One size', 'Black', 9267589),
        ('Tortoiseshell Sunglasses', 2_600, 'item', 'Eyewear', 'One size', 'Tortoiseshell', 37736602),
        ('Travel Jewellery Case', 2_300, 'item', 'Accessory', 'One size', 'Taupe / black', 28973056),
        ('Occasion Mini Bag', 3_900, 'item', 'Mini bag', 'One size', 'Gold / black / ivory', 9267589),
    ],
    'Footwear': [
        ('Classic Black Leather-Feel Loafers', 5_800, 'pair', 'Loafers', 'EU 36–45', 'Black', 19556446),
        ('Polished Office Court Shoes', 5_200, 'pair', 'Court shoes', 'EU 36–42', 'Black / nude', 10259873),
        ('Champagne Occasion Heels', 5_500, 'pair', 'Heels', 'EU 36–42', 'Champagne', 34871894),
        ('Minimal Black Evening Heels', 5_800, 'pair', 'Heels', 'EU 36–42', 'Black', 14174469),
        ('Everyday Leather-Feel Flats', 3_900, 'pair', 'Flats', 'EU 36–42', 'Black / tan', 12879627),
        ('White Minimal Trainers', 4_800, 'pair', 'Trainers', 'EU 36–45', 'White', 19556449),
        ('Classic Men’s Derby Shoes', 6_800, 'pair', 'Formal shoes', 'EU 39–46', 'Black / brown', 31129832),
        ('Suede-Feel Loafers', 5_900, 'pair', 'Loafers', 'EU 39–45', 'Camel / navy', 7608463),
        ('Girls’ School Shoes', 2_500, 'pair', 'School shoes', 'EU 28–39', 'Black', 2529148),
        ('Boys’ School Shoes', 2_700, 'pair', 'School shoes', 'EU 30–42', 'Black', 25381178),
        ('Bridal Satin Court Shoes', 6_200, 'pair', 'Bridal shoes', 'EU 36–42', 'Ivory', 13923692),
        ('Leather-Feel Weekend Slides', 2_900, 'pair', 'Slides', 'EU 36–45', 'Black / tan', 22500809),
    ],
}



LEGACY_PROPOSAL_DESCRIPTION = (
    'A considered LUXHARI selection. Enquire to confirm exact specifications, sizes, colours, '
    'materials, current availability, final price and lead time before ordering.'
)


def customer_product_copy(category: str) -> str:
    return CATEGORY_PRODUCT_COPY.get(category, LEGACY_PROPOSAL_DESCRIPTION)

def quarantine_unreviewed_seed_products() -> int:
    """Disable only untouched legacy starter rows that carried synthetic sample stock.

    Product names, prices, stored stock values, image URLs, category, variants and owner-uploaded media are kept.
    The enquiry-only flag blocks unverified stock from being sold until the owner reviews it.
    Rows with any edited description are treated as owner-reviewed and are not changed.
    """
    from .seed_catalog import DESCRIPTIONS

    starter_descriptions = {category: description for category, description in DESCRIPTIONS.items() if category != 'Inspiration'}
    changed = 0
    candidates = Product.query.filter(Product.archived.is_(False), Product.category.in_(list(starter_descriptions.keys()))).all()
    for item in candidates:
        if item.description != starter_descriptions.get(item.category):
            continue
        # Keep the stored legacy stock figure intact for owner review and backup.
        # The enquiry-only flag prevents any unreviewed starter row from being sold as stock.
        item.custom_order = True
        item.description = customer_product_copy(item.category)
        changed += 1
    return changed

def ensure_expanded_catalogue() -> int:
    """Insert the curated expansion once, without modifying any existing products."""
    marker = Setting.query.filter_by(key='catalogue_expansion_20261225_v2').first()
    if marker:
        return 0

    created = 0
    for category, products in EXTENDED_CATALOG.items():
        existing_names = {
            (name or '').strip().casefold()
            for name, in db.session.query(Product.name).filter(Product.category == category).all()
        }
        for index, (name, price, unit, product_type, sizes, colors, photo_id) in enumerate(products):
            if name.casefold() in existing_names:
                continue
            image_url = pexels(photo_id, 900)
            item = Product(
                name=name,
                category=category,
                product_type=product_type,
                description=customer_product_copy(category),
                price=float(price),
                unit_label=unit,
                stock=0,
                sizes=sizes,
                colors=colors,
                image=image_url,
                external_image=image_url,
                featured=False,
                custom_order=True,
                archived=False,
                loves=0,
            )
            db.session.add(item)
            created += 1

    db.session.add(Setting(
        key='catalogue_expansion_20261225_v2',
        value=f'Added {created} enquiry-first catalogue proposals. These are not verified stock.',
    ))
    return created
