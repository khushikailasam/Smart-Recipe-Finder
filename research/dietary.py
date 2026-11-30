import re
ALLERGENS={
'peanuts':'peanut|peanuts|groundnut|groundnuts|arachis',
 'tree nuts':'almond|almonds|cashew|cashews|walnut|walnuts|pecan|pecans|pistachio|pistachios|hazelnut|hazelnuts|macadamia|brazil nut|pine nut|pine nuts|praline|marzipan',
 'dairy':'milk|cheese|cream|butter|ghee|whey|casein|caseinate|yogurt|yoghurt|curd|paneer|lactose|buttermilk',
 'eggs':'egg|eggs|albumin|mayonnaise|meringue|ovalbumin',
 'wheat':'wheat|flour|bread|breadcrumbs|seitan|semolina|couscous|bulgur|pasta|noodles|spelt|farro',
 'soy':'soy|soya|soybean|soybeans|tofu|tempeh|edamame|miso|tamari',
 'fish':'fish|anchovy|anchovies|salmon|tuna|cod|tilapia|sardine|sardines|trout|mackerel|halibut|haddock|bass|snapper|pollock|bonito|worcestershire',
 'shellfish':'shellfish|shrimp|prawn|prawns|crab|lobster|crayfish|crawfish|oyster|oysters|clam|clams|mussel|mussels|scallop|scallops|squid|octopus|calamari',
 'sesame':'sesame|tahini|tahina|benne|gingelly'}
MEAT='chicken|beef|pork|bacon|ham|lamb|mutton|veal|turkey|duck|goose|venison|sausage|pepperoni|salami|meat|gelatin|gelatine|lard|tallow|suet|rennet|anchovy|broth|stock|bouillon|shortening'
def normalize(s): return ' '.join(re.findall(r'\w+',str(s).casefold()))
def make_filter(allergens=(),avoid=(),vegetarian=False):
    terms=[]
    for a in allergens: terms.extend(ALLERGENS[a].split('|'))
    if vegetarian: terms.extend((MEAT+'|'+ALLERGENS['eggs']+'|'+ALLERGENS['fish']+'|'+ALLERGENS['shellfish']).split('|'))
    terms.extend(avoid)
    normalized={normalize(x) for x in terms}-{''}
    pattern=re.compile(r'\b(?:'+'|'.join(re.escape(x) for x in sorted(normalized))+r')\b') if normalized else None
    return lambda text: bool(pattern and pattern.search(normalize(text)))
