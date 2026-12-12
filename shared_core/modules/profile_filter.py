"""Exact exported profile membership, not a determination of vehicle applicability."""
import re
PROFILE_ID=re.compile(r'[0-9a-fA-F]{16}')
def profile_rows(data,profile_id):
    if not PROFILE_ID.fullmatch(profile_id):raise ValueError('Expected 16 hexadecimal profile ID characters')
    p=profile_id.lower()
    desc=[r for r in data.get('profile_descriptions',[]) if r['profile_id'].lower()==p]
    if len(desc)!=1:raise ValueError('Profile description missing or ambiguous')
    members={r['document_id'] for r in data.get('document_applicability',[]) if r['profile_id'].lower()==p}
    return desc[0],[r for r in data.get('document_catalog',[]) if r['document_id'] in members]
