#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Writes host/roots.c, the roots of trust for TLS, from the certificates of the PC's own list (Mozilla's, in
/etc/ssl/certs of Debian and Ubuntu). BearSSL wants of each root its name as it stands in the certificate and its
public key; this script cuts the two out. No certificate is fetched from anywhere.

  python3 host/roots.py                        writes host/roots.c
  python3 host/roots.py --check                fails if host/roots.c is not what would be written now
  python3 host/roots.py --test CERT.pem OUT.c  one root that a test has made up, for a program that never gets into a car

Wikipedia's certificates have come from Let's Encrypt (ISRG), DigiCert and GlobalSign; the others are the large ones
that a change of theirs would most likely go to. A car's app is not updated quickly: better a few more than one too few."""
import base64
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CERTS = Path('/etc/ssl/certs')
ROOTS = ['ISRG_Root_X1', 'ISRG_Root_X2', 'DigiCert_Global_Root_G2', 'DigiCert_Global_Root_G3', 'GlobalSign_Root_CA_-_R3', 'GlobalSign_Root_CA_-_R6',
         'USERTrust_RSA_Certification_Authority', 'USERTrust_ECC_Certification_Authority', 'GTS_Root_R1', 'GTS_Root_R4', 'Amazon_Root_CA_1',
         'Sectigo_Public_Server_Authentication_Root_R46', 'Sectigo_Public_Server_Authentication_Root_E46']
RSA = bytes.fromhex('2a864886f70d010101')                 # the numbers of the kinds of key, as they stand in a certificate
EC = bytes.fromhex('2a8648ce3d0201')
CURVES = {bytes.fromhex('2a8648ce3d030107'): 'BR_EC_secp256r1', bytes.fromhex('2b81040022'): 'BR_EC_secp384r1', bytes.fromhex('2b81040023'): 'BR_EC_secp521r1'}


def parts(b):
    """the pieces of a DER value that holds others -> [(tag, the whole piece, its content)]"""
    out, i = [], 0
    while i < len(b):
        n, k = b[i + 1], i + 2
        if n & 0x80:
            k += n & 0x7F
            n = int.from_bytes(b[i + 2:k], 'big')
        if k + n > len(b): raise ValueError('a certificate that ends too early')
        out.append((b[i], b[i:k + n], b[k:k + n]))
        i = k + n
    return out


def root(name):
    pem = (name if isinstance(name, Path) else CERTS / f'{name}.pem').read_text()
    der = base64.b64decode(pem.split('-----BEGIN CERTIFICATE-----')[1].split('-----END CERTIFICATE-----')[0])
    tbs = parts(parts(parts(der)[0][2])[0][2])
    if tbs[0][0] == 0xA0: tbs = tbs[1:]                    # the version, where it is given
    subject, key = tbs[4][1], parts(tbs[5][2])            # serial, algorithm, issuer, validity, subject, key
    if tbs[2][1] != subject: raise ValueError(f'{name} is no root: somebody else signed it')
    kind, bits = parts(key[0][2]), key[1][2]
    if bits[0]: raise ValueError(f'{name}: a key of odd length')
    if kind[0][2] == RSA:
        n, e = (p[2].lstrip(b'\0') for p in parts(parts(bits[1:])[0][2]))
        return subject, 'RSA', {'N': n, 'E': e}, None
    if kind[0][2] == EC and kind[1][2] in CURVES and bits[1] == 4:
        return subject, 'EC', {'Q': bits[1:]}, CURVES[kind[1][2]]
    raise ValueError(f'{name}: a kind of key that is not known here')


def table(name, b):
    lines = [', '.join(f'0x{v:02X}' for v in b[i:i + 16]) for i in range(0, len(b), 16)]
    return f'static const unsigned char {name}[] = {{\n  ' + ',\n  '.join(lines) + '\n};\n'


def text(roots=ROOTS):
    said = lambda n: 'FOR A TEST ONLY' if isinstance(n, Path) else n.replace('_', ' ')
    out = ['/* SPDX-License-Identifier: MIT\n * The roots of trust for TLS. Written by host/roots.py from the certificates of a PC\'s list: do not change it by hand.\n'
           f' * {len(roots)} roots: ' + ', '.join(map(said, roots)) + ' */\n#include <bearssl.h>\n']
    entries = []
    for i, name in enumerate(roots):
        subject, kind, numbers, curve = root(name)
        out.append(table(f'TA{i}_DN', subject) + ''.join(table(f'TA{i}_{kind}_{k}', v) for k, v in numbers.items()))
        at = ', '.join(f'(unsigned char *)TA{i}_{kind}_{k}, sizeof TA{i}_{kind}_{k}' for k in numbers)
        key = f'BR_KEYTYPE_RSA, {{ .rsa = {{ {at} }} }}' if kind == 'RSA' else f'BR_KEYTYPE_EC, {{ .ec = {{ {curve}, {at} }} }}'
        entries.append(f'  {{ {{ (unsigned char *)TA{i}_DN, sizeof TA{i}_DN }}, BR_X509_TA_CA, {{ {key} }} }},     /* {said(name)} */\n')
    out.append('const br_x509_trust_anchor net_roots[] = {\n' + ''.join(entries) + '};\nconst unsigned net_roots_n = sizeof net_roots / sizeof *net_roots;\n')
    return '\n'.join(out)


if __name__ == '__main__':
    f = HERE / 'roots.c'
    if sys.argv[1:2] == ['--test'] and len(sys.argv) == 4:
        Path(sys.argv[3]).write_text(text([Path(sys.argv[2])]))
        sys.exit(0)
    if sys.argv[1:] == ['--check']:
        sys.exit(0 if f.exists() and f.read_text() == text() else f'{f} is not what host/roots.py writes from this PC\'s certificates')
    f.write_text(text())
    print(f'{f}: {len(ROOTS)} roots')
