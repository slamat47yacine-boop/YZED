RW#navbar {gy10, , , pad=16 g=16} [
  TX2="SaaS Dashboard" {gy90, , , tw=b ts=3}
  BT1#login_btn="Sign In" {bl, 2, , wT bl80H} !c{open:login}
]
RW#pricing_cards {gy10, , , pad=24 g=16} [
  CD1 {w, , , pad=16} [
    TX3="Basic Plan" {gy80, , , tw=m}
    TX4="Free" {gy90, 2, , tw=b ts=3}
    BT1="Sign Up" {gy90, 2, , wT}
  ]
  CD1 {w, , , pad=16} [
    TX3="Premium Plan" {gy80, , , tw=m}
    TX4="$10/month" {gy90, 2, , tw=b ts=3}
    BT1="Sign Up" {gy90, 2, , wT}
  ]
  CD1 {w, , , pad=16} [
    TX3="Enterprise Plan" {gy80, , , tw=m}
    TX4="$20/month" {gy90, 2, , tw=b ts=3}
    BT1="Sign Up" {gy90, 2, , wT}
  ]
]
MD1#login {w, , , pad=24} [
  TX2="Welcome" {gy90, , , tw=b ts=3}
  IN1="Email" {w, 2}
  BT1="Close" {gy20, 2, , gy90T} !c{close:login}
]
