"""Read-only verification. No key management, account lookups or signing."""
import time
from agent import require,sha

SIGNER='a434b6747e6c5d0b14e73837a46b39f4816ab25b42d1833d6f767bf867cf616d'
JBR='6eb3d4bbd1cc7d292aafb8067889dd87195f19c9ab46da07c4bc83756177041b'

def cert_checks(path,g):
    from cryptography import x509
    from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
    from datetime import datetime,timezone
    buf=path.read_bytes()
    certs=x509.load_pem_x509_certificates(buf) if b'BEGIN CERTIFICATE' in buf else [x509.load_der_x509_certificate(buf)]
    leaves=[x for x in certs if not x.extensions.get_extension_for_class(x509.BasicConstraints).value.ca]
    require(len(leaves)==1,'expected a single non-CA signing certificate')
    cert=leaves[0];chain=[cert]
    while chain[-1].issuer!=chain[-1].subject:
        parents=[c for c in certs if c.subject==chain[-1].issuer and c not in chain and c.extensions.get_extension_for_class(x509.BasicConstraints).value.ca]
        require(len(parents)==1,'certificate chain gap or ambiguity')
        chain[-1].verify_directly_issued_by(parents[0]);chain.append(parents[0])
    chain[-1].verify_directly_issued_by(chain[-1])
    require(len(chain)==len(certs)>=2 and all(c.not_valid_before_utc<=datetime.now(timezone.utc)<c.not_valid_after_utc for c in certs),
            'unexpected chain hierarchy or validity')
    spki=sha(cert.public_key().public_bytes(Encoding.DER,PublicFormat.SubjectPublicKeyInfo))
    require(spki==g['public_key_sha256'],'certificate public key mismatch')
    return dict(public_key_sha256=spki,certificate_sha256=sha(cert.public_bytes(Encoding.DER)),expires=cert.not_valid_after_utc.isoformat(),
        chain_length=len(chain),leaf_index=certs.index(cert))

def verify_profile_fields(verified,t,cert):
    from cryptography import x509
    from cryptography.hazmat.primitives.serialization import Encoding
    require(verified.get('verifiedPassed') is True,'profile failed SDK verification')
    x=verified['content'];b=x['bundle-info'];valid=x['validity']
    require(x['type']=='release' and x['app-distribution-type']=='app_gallery' and b['bundle-name']==t['bundleName']
            and b['app-identifier']==t['appId'] and b['apl']=='normal','wrong profile purpose or app')
    require(not x.get('acls',{}).get('allowed-acls') and not x.get('permissions'),'unexpected granted capabilities')
    leaf=x509.load_pem_x509_certificate(b['distribution-certificate'].encode())
    require(sha(leaf.public_bytes(Encoding.DER))==cert['certificate_sha256'],'profile assigned to another key')
    require(valid['not-before']<=time.time()<valid['not-after'],'profile not currently valid')
    return dict(profile_type=x['type'],distribution=x['app-distribution-type'],valid_until=valid['not-after'],
        appId=b['app-identifier'],bundle=b['bundle-name'],certificate_sha256=cert['certificate_sha256'])
