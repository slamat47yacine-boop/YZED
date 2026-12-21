NV#top_nav {gy90, , , pad=16 g=16} [
  TX2="NovaCloud Enterprise" {w, , , tw=b ts=3}
  BT1#btn_upgrade="Upgrade Plan" {bl, 2, , wT bl80H} !c{open:upgrade}
  BT1#btn_login="Sign In" {gy20, 2, , gy90T} !c{open:login}
]
RW#hero {gy10, , , pad=24 g=16} [
  CD1 {w, 2, , pad=24} [
    TX1="Deploy at Scale with WDL v1.0" {gy90, , , tw=b ts=4}
    TX3="Real-time offline AI studio, zero external APIs, pure speed." {gy60, , , tw=m}
    BT1="Get Started" {bl, 2, , wT bl80H} !c{open:upgrade}
  ]
]
RW#kpi_strip {gy10, , , pad=24 g=16} [
  CD1 {w, 2, , pad=16} [
    TX3="Active Nodes" {gy60, , , tw=m}
    TX2="128" {gy90, , , tw=b ts=4}
    TX4="+14% this week" {bl, , , tw=b}
  ]
  CD1 {w, 2, , pad=16} [
    TX3="Latency (p95)" {gy60, , , tw=m}
    TX2="18ms" {gy90, , , tw=b ts=4}
    TX4="Local Ollama" {bl, , , tw=b}
  ]
  CD1 {w, 2, , pad=16} [
    TX3="Tokens / Sec" {gy60, , , tw=m}
    TX2="42.5" {gy90, , , tw=b ts=4}
    TX4="qwen2.5-coder:3b" {bl, , , tw=b}
  ]
  CD1 {w, 2, , pad=16} [
    TX3="Monthly Cost" {gy60, , , tw=m}
    TX2="$0.00" {gy90, , , tw=b ts=4}
    TX4="100% Offline" {bl, , , tw=b}
  ]
]
RW#pricing_tier {gy10, , , pad=24 g=16} [
  CD1 {w, 2, , pad=24} [
    TX3="Starter" {gy60, , , tw=m}
    TX2="$0/mo" {gy90, , , tw=b ts=4}
    TX4="1 local workspace + live studio" {gy70, , , tw=m}
    BT1="Select Starter" {gy20, 2, , gy90T} !c{alert:Starter Plan Active!}
  ]
  CD1 {gy90, 2, , pad=24} [
    TX3="Pro" {gy20, , , tw=m}
    TX2="$19/mo" {w, , , tw=b ts=4}
    TX4="Unlimited WDL components & macros" {gy20, , , tw=m}
    BT1="Upgrade to Pro" {bl, 2, , wT bl80H} !c{open:upgrade}
  ]
  CD1 {w, 2, , pad=24} [
    TX3="Enterprise" {gy60, , , tw=m}
    TX2="$79/mo" {gy90, , , tw=b ts=4}
    TX4="Dedicated cluster & custom DSL rules" {gy70, , , tw=m}
    BT1="Contact Sales" {gy20, 2, , gy90T} !c{open:login}
  ]
]
RW#recent_projects {gy10, , , pad=24 g=16} [
  CD1 {w, 2, , pad=16} [
    TX3="WDL Compiler v1.0" {gy90, , , tw=b}
    TX4="Nested flex layouts & modal states" {gy60, , , tw=m}
    BT1="Inspect" {bl, 2, , wT} !c{alert:Compiler status: READY}
  ]
  CD1 {w, 2, , pad=16} [
    TX3="Ollama Bridge" {gy90, , , tw=b}
    TX4="Local inference pipeline via HTTP" {gy60, , , tw=m}
    BT1="Inspect" {bl, 2, , wT} !c{alert:Ollama connected on :11434}
  ]
  CD1 {w, 2, , pad=16} [
    TX3="AI Prompt Engine" {gy90, , , tw=b}
    TX4="1529-byte SKILL.md system prompt" {gy60, , , tw=m}
    BT1="Inspect" {bl, 2, , wT} !c{alert:Prompt size: 1529 bytes}
  ]
]
MD1#login {w, 2, , pad=24} [
  TX2="Sign In to NovaCloud" {gy90, , , tw=b ts=3}
  IN1="Work Email" {w, 2}
  IN1="Password" {w, 2}
  BT1="Continue" {bl, 2, , wT bl80H} !c{alert:Authenticated locally!}
  BT1="Close" {gy20, 2, , gy90T} !c{close:login}
]
MD1#upgrade {w, 2, , pad=24} [
  TX2="Upgrade Your Workspace" {gy90, , , tw=b ts=3}
  IN1="Organization Name" {w, 2}
  IN1="Billing Email" {w, 2}
  BT1="Confirm Upgrade" {bl, 2, , wT bl80H} !c{alert:Workspace upgraded to Pro!}
  BT1="Cancel" {gy20, 2, , gy90T} !c{close:upgrade}
]
