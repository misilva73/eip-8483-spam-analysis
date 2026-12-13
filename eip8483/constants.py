"""Protocol constants (MODEL.md section 7.1).

EIP-8483 values are taken from EIPs commit 03b1c726e1f3c8a2a3ad3a9793e7253c110bb811
(EIPS/eip-8483.md, last touched 2026-12-10). Provisional EIP values are scenario inputs.
"""

WEI_PER_ETH = 10**18
WEI_PER_GWEI = 10**9

# Block and fee market (Glamsterdam, 200M gas limit per gas budget, EIP-8037)
BLOCK_TIME_S = 12
BLOCKS_PER_HOUR = 3600 // BLOCK_TIME_S  # 300
BLOCKS_PER_DAY = 24 * BLOCKS_PER_HOUR  # 7,200
G = 200_000_000  # block gas limit, per gas budget
T_G = G // 2  # EIP-1559 gas target
D_B = 8  # base-fee max change denominator

# EIP-8483 validator registration contract
M_R = 1024  # MAX_VALIDATOR_PQ_REGISTRATION_REQUESTS_PER_BLOCK (drain rate)
T_R = 512  # TARGET_VALIDATOR_PQ_REGISTRATION_REQUESTS_PER_BLOCK
F_MIN_WEI = 1  # MIN_PQ_REGISTRATION_REQUEST_FEE
D_R = 17  # PQ_REGISTRATION_REQUEST_FEE_UPDATE_FRACTION
F_PRE_WEI = 500_000_000_000_000  # PRE_FORK_PQ_REGISTRATION_REQUEST_FEE (0.0005 ETH)
CALLDATA_BYTES = 2014  # 48 BLS pubkey + 72 PQ data + 1894 leanXMSS signature
STORAGE_WORDS_PER_REQUEST = 5

EIPS_COMMIT = "03b1c726e1f3c8a2a3ad3a9793e7253c110bb811"
