"""Validate patch sites without distributing instruction strings."""
from hashlib import sha256


def fingerprint(words):
    return sha256(b"".join(w.to_bytes(2,"big") for w in words)).hexdigest()


def matches(words, signature):
    offsets, digest = signature
    return fingerprint(words[i] for i in offsets) == digest


def locate(words, signature, end=0x1000):
    """Recheck candidate addresses. Exclude editable nibbles from the digest."""
    masks, digest, sites = signature
    candidates = [i for i in sites if i + len(masks) < end
                  and fingerprint(words[i+j]&mask for j,mask in enumerate(masks))==digest]
    return candidates[0] if len(candidates)==1 else None
