"""Pure presentation tokens; no I/O, GUI or diagnostic dependencies."""
THEMES = {
    'Light': {'bg':'#F5F7F9','surface':'#FFFFFF','alt':'#EEF2F5','border':'#C5CED6','grid':'#DCE2E7','text':'#14212E','muted':'#4A5A6A','disabled':'#7C8A97','accent':'#0B5F86','focus':'#0B5F86','selection':'#CDE4F5','success':'#1A6B2D','warning':'#7A4B00','error':'#B3261E','live':'#1A6B2D','replay':'#6B4FB3','historical':'#8A5A00','synthetic':'#5A6570','unverified':'#9C3D00','unknown':'#4A5A6A','banner_bg':'#FFF0C2','banner_fg':'#5C3D00','series':('#0B5F86','#9C3D00','#6B4FB3','#1A6B2D')},
    'Dark': {'bg':'#161B22','surface':'#1F2630','alt':'#252D38','border':'#3A4553','grid':'#2C3542','text':'#E6EDF3','muted':'#A9B6C3','disabled':'#6E7B88','accent':'#4FB3E0','focus':'#7FD0F5','selection':'#284B64','success':'#62C878','warning':'#E8B44C','error':'#FF7B72','live':'#57C46F','replay':'#A994E8','historical':'#E0B24F','synthetic':'#9AA6B2','unverified':'#F08A4B','unknown':'#A9B6C3','banner_bg':'#3D3010','banner_fg':'#F2D38A','series':('#4FB3E0','#F08A4B','#A994E8','#62C878')},
}
# Rollback palette, independent of diagnostic state semantics.
THEMES['Legacy'] = dict(THEMES['Light'], bg='#F3F5F7',surface='#FFFFFF',text='#182838',selection='#CDE4F5')
SCALES = (100,125,150,175,200)
FONT_SIZES = {'Small':10,'Body':11,'Heading':14,'Title':18,'Value':20,'Mono':11}
FONT_PREFERENCE = ('Atkinson Hyperlegible','Atkinson Hyperlegible Next','Segoe UI','Noto Sans','DejaVu Sans')
MONO_PREFERENCE = ('Cascadia Mono','Consolas','Noto Sans Mono','DejaVu Sans Mono')
ORIGINS = ('live','replay','historical','synthetic','unknown')
FRESHNESS = ('fresh','stale','not_applicable','unknown')
VERIFICATION = ('verified','unverified','withheld','unknown')
AVAILABILITY = ('value','missing','not_supported','not_interrogated','withheld')
GLYPHS = {'LIVE':'●','STALE':'◐','REPLAY':'▶','HISTORICAL':'▲','SYNTHETIC':'◇','UNVERIFIED':'◆','UNKNOWN':'?','WITHHELD':'—'}


def scale_value(scale):
    return scale if type(scale) is int and scale in SCALES else 100


def resolve_family(families, preferred=FONT_PREFERENCE):
    available = {name.casefold():name for name in families}
    return next((available[name.casefold()] for name in preferred if name.casefold() in available),None)


def provenance(origin, freshness='not_applicable', verification='unknown', availability='value', reason='', observed_utc=None, source_ref=None):
    for value, allowed in ((origin,ORIGINS),(freshness,FRESHNESS),(verification,VERIFICATION),(availability,AVAILABILITY)):
        if value not in allowed: raise ValueError('Unknown provenance dimension')
    if origin!='live' and freshness not in ('not_applicable','unknown'):
        raise ValueError('Freshness applies only to live-origin values')
    return dict(origin=origin,freshness=freshness,verification=verification,availability=availability,reason=reason,observed_utc=observed_utc,source_ref=source_ref)


def present(value, unit, prov, *, numeric_format=None):
    try:p=provenance(**prov)
    except (TypeError,ValueError) as exc:raise ValueError('Invalid provenance') from exc
    if value is not None and type(value) not in (int,float):raise ValueError('Invalid numeric observation')
    if not isinstance(unit,str):raise ValueError('Invalid observation unit')
    missing=p['availability']!='value' or value is None or p['verification']=='withheld'
    # Refuse non-finite numbers without importing a library; zero is a valid measured value.
    if isinstance(value,float) and (value!=value or value in (float('inf'),float('-inf'))): missing=True
    origin=p['origin']; badges=[origin.upper()]
    if origin=='live':
        badges=['LIVE' if p['freshness']=='fresh' else 'STALE' if p['freshness']=='stale' else 'UNKNOWN']
    if origin=='live' and missing:badges=['UNKNOWN']
    if p['verification']=='unverified' or (p['verification']=='unknown' and origin in ('replay','historical','unknown') and not missing): badges.append('UNVERIFIED')
    if p['verification']=='withheld' or p['availability']=='withheld': badges.append('WITHHELD')
    if missing and 'WITHHELD' not in badges and 'UNKNOWN' not in badges: badges.append('UNKNOWN')
    reason=p['reason'] or (p['availability'].replace('_',' ') if p['availability']!='value' else 'value unavailable' if missing else '')
    text='—' if missing else (numeric_format % value if numeric_format else str(value))+((' '+unit) if unit else '')
    accessible=', '.join([text]+badges+([reason] if reason else []))
    return dict(text=text,badges=tuple(badges),reason=reason,accessible_text=accessible,provenance=p)


def contrast(a,b):
    def luminance(h):
        vals=[int(h[i:i+2],16)/255 for i in (1,3,5)]
        vals=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in vals]
        return sum(v*w for v,w in zip(vals,(.2126,.7152,.0722)))
    lo,hi=sorted((luminance(a),luminance(b)))
    return (hi+.05)/(lo+.05)
