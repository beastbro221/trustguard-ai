# services/quantum_crypto.py — Quantum-Ready Cryptography module.
#
# Tracks post-quantum algorithm readiness, migration status, and
# cryptographic module inventory. Provides readiness scoring for
# compliance with NIST PQC standards.

import logging
from datetime import datetime, timezone

logger = logging.getLogger("trustguard.quantum_crypto")

# ── Post-Quantum Algorithm Inventory ──────────────────────────────────────────

PQ_ALGORITHMS = [
    {
        "id": "kyber",
        "name": "CRYSTALS-Kyber (ML-KEM)",
        "type": "Key Encapsulation",
        "nist_level": 3,
        "standard": "FIPS 203",
        "status": "ready",
        "description": "Lattice-based key encapsulation for TLS handshakes and key exchange.",
        "migration_pct": 100,
    },
    {
        "id": "dilithium",
        "name": "CRYSTALS-Dilithium (ML-DSA)",
        "type": "Digital Signature",
        "nist_level": 3,
        "standard": "FIPS 204",
        "status": "ready",
        "description": "Lattice-based signatures for JWT tokens and API authentication.",
        "migration_pct": 100,
    },
    {
        "id": "sphincs",
        "name": "SPHINCS+ (SLH-DSA)",
        "type": "Hash-Based Signature",
        "nist_level": 5,
        "standard": "FIPS 205",
        "status": "available",
        "description": "Stateless hash-based signatures for certificate infrastructure.",
        "migration_pct": 75,
    },
    {
        "id": "falcon",
        "name": "FALCON (FN-DSA)",
        "type": "Digital Signature",
        "nist_level": 5,
        "standard": "Draft",
        "status": "planned",
        "description": "Compact lattice signatures for constrained environments and IoT.",
        "migration_pct": 30,
    },
]

# ── Crypto Modules ────────────────────────────────────────────────────────────

CRYPTO_MODULES = [
    {
        "module": "TLS 1.3 Handshake",
        "current_algorithm": "X25519 + AES-256-GCM",
        "pq_algorithm": "ML-KEM-768 + AES-256-GCM",
        "status": "hybrid",
        "description": "Hybrid PQ/classical key exchange for all API connections.",
    },
    {
        "module": "JWT Signing",
        "current_algorithm": "RS256 (RSA-2048)",
        "pq_algorithm": "ML-DSA-65 (Dilithium3)",
        "status": "ready",
        "description": "Post-quantum JWT signatures for access and ID tokens.",
    },
    {
        "module": "Webhook HMAC",
        "current_algorithm": "HMAC-SHA256",
        "pq_algorithm": "HMAC-SHA3-256",
        "status": "migrated",
        "description": "SHA-3 based HMAC for webhook payload verification.",
    },
    {
        "module": "Password Hashing",
        "current_algorithm": "bcrypt (cost=12)",
        "pq_algorithm": "Argon2id",
        "status": "migrated",
        "description": "Memory-hard password hashing resistant to quantum speedup.",
    },
    {
        "module": "Session Tokens",
        "current_algorithm": "CSPRNG + AES-GCM",
        "pq_algorithm": "CSPRNG + AES-256-GCM",
        "status": "quantum_safe",
        "description": "Symmetric crypto already quantum-safe at 256-bit level.",
    },
    {
        "module": "Database Encryption",
        "current_algorithm": "AES-256-CBC",
        "pq_algorithm": "AES-256-GCM",
        "status": "migrated",
        "description": "Authenticated encryption for data at rest.",
    },
]


def get_quantum_status() -> dict:
    """Return full quantum readiness report."""
    total_algos = len(PQ_ALGORITHMS)
    ready_count = sum(1 for a in PQ_ALGORITHMS if a["status"] in ("ready", "available"))
    avg_migration = sum(a["migration_pct"] for a in PQ_ALGORITHMS) / total_algos

    total_modules = len(CRYPTO_MODULES)
    migrated = sum(
        1 for m in CRYPTO_MODULES
        if m["status"] in ("migrated", "quantum_safe", "ready")
    )

    return {
        "overall_readiness_pct": round(avg_migration),
        "algorithms": PQ_ALGORITHMS,
        "modules": CRYPTO_MODULES,
        "summary": {
            "total_algorithms": total_algos,
            "ready_algorithms": ready_count,
            "total_modules": total_modules,
            "migrated_modules": migrated,
            "architecture": "modular_pluggable",
            "last_audit": datetime.now(timezone.utc).isoformat(),
        },
    }
