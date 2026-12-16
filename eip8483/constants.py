"""Protocol constants (MODEL.md section 7).

EIP-8483 values from the hegota-devnet-1 contract (ethereum/sys-asm#62 at bc5fa024, implementing
ethereum/EIPs#12927); CONTRACT names it in provenance blocks. The dynamic-fee constants (T_R, D_R, F_MIN_WEI) are those of the earlier
revision c589aaac, kept for the dynamic-fee comparison policy.
"""

WEI_PER_ETH = 10**18
WEI_PER_GWEI = 10**9

# Block and fee market (Glamsterdam: 200M gas limit per gas budget, EIP-8037)
BLOCK_TIME_S = 12
BLOCKS_PER_HOUR = 3600 // BLOCK_TIME_S  # 300
BLOCKS_PER_DAY = 24 * BLOCKS_PER_HOUR  # 7,200
G = 200_000_000  # block gas limit, per gas budget
T_G = G // 2  # EIP-1559 gas target
D_B = 8  # base-fee max change denominator

# EIP-8483 registration contract
M_R = 1024  # requests dequeued per block after activation
F_WEI = 500_000_000_000_000  # constant fee, before and after activation (0.0005 ETH)
CONTRACT = "ethereum/sys-asm#62 at bc5fa024 (ethereum/EIPs#12927)"

# Dynamic-fee comparison policy (EIP-7002-style excess fee after activation)
T_R = 512  # target requests per block
F_MIN_WEI = 1
D_R = 17  # fee update fraction
