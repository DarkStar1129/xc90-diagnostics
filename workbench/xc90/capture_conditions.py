"""User-reported conditions, kept separate from vehicle measurements."""
FIELDS = {
    'ignition': ('unknown', 'off', 'I', 'II'),
    'engine': ('unknown', 'off', 'idling'),
    'passenger_door': ('unknown', 'open', 'closed'),
    'lower_hatch': ('unknown', 'open', 'closed'),
    'charger': ('unknown', 'connected', 'disconnected'),
    'blower': ('unknown', 'off', 'on'),
}

def normalize(values=None):
    if values is None:values={}
    if not isinstance(values,dict) or set(values)-set(FIELDS):raise ValueError('Unknown capture condition field.')
    result={}
    for key,options in FIELDS.items():
        value=values.get(key,'unknown')
        if value not in options:raise ValueError('Invalid capture condition: '+key)
        result[key]=value
    return result


def describe(values):
    if not values:return 'Reported conditions: not recorded.'
    try:values=normalize(values)
    except ValueError:return 'Reported conditions: invalid; unknown.'
    return 'Reported conditions (not measured): '+', '.join(k.replace('_',' ')+'='+v for k,v in values.items())
