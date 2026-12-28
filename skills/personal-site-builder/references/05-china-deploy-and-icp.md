# 05 · Mainland China Fast-Open, WeChat Direct Access & Personal ICP Runbook

## 1. Why GitHub Pages Alone Is Not Enough in Mainland China

- GitHub Pages works globally for free, but in Mainland China it suffers from unstable latency/timeouts and triggers **"未备案 / 风险提示" blocks inside WeChat** when sharing links with friends or embedding in WeChat Moments/Channels.
- **Cost-Optimal Architecture (~¥35–¥99/year total)**:
  1. **Domestic Cloud Server (e.g., Aliyun South China / Shenzhen ECS Economic-e, 2C2G, 3 Mbps fixed bandwidth, Ubuntu 24.04)** — provides MIIT ICP filing quota & compliant domestic origin hosting (Nginx serving static `dist/`).
  2. **Aliyun ESA Free Tier (¥0)** — sits in front of the ECS as global + Mainland China edge CDN + automatic free HTTPS. Static assets/videos are served from edge PoPs so the ECS's 3 Mbps bandwidth never bottlenecks!
  3. **Bill-Shock Protection**: Immediately enable ESA's **Overage Rate-Limiting (`超量限速不计费`)** rule in the ESA console instead of pay-as-you-go overage so DDoS or traffic spikes can never generate unexpected bills.

## 2. Pre-Filing Compliance Checklist (Personal ICP Filing)

Personal ICP filings are rejected most often for preventable website content issues:
- **Zero Interactive / UGC Features**: Remove all comment boxes, guestbooks, login forms, or message submission endpoints before filing. Replace with a **static email & social links card** (`mailto:` + copy button).
- **Non-Commercial Personal Identity**: Keep site title and meta description strictly personal (avoid company/enterprise names, commercial services, or "studio/platform" corporate wording in the filing name).
- **Keep Site Live & Accessible**: Ensure the domain resolves cleanly and matches the filed personal content during review.
- **Verification Responsiveness**:
  - Answer the cloud provider's preliminary verification call (`95187` / `0571-*` for Aliyun).
  - Complete the MIIT `12381` SMS verification within **24 hours** (SMS code + phone number + last 6 digits of ID).

## 3. Post-Approval Cutover Runbook (4 Steps)

1. **Display Exact Provincial ICP Number in Footer**:
   - Check local bureau rules! For example, **Guangdong personal sites** must display the **primary subject ICP number** (`粤ICP备XXXXXXXX号`, **without `-1`**), linked directly to `https://beian.miit.gov.cn/`.
2. **Deploy Static Build to Domestic ECS (Nginx)**:
   - Serve `dist/` with Nginx: enable `gzip on;`, `Accept-Ranges bytes;` (critical for Safari MP4 streaming), long `Cache-Control` on versioned/immutable assets, and clean `try_files $uri $uri/ =404;`.
   - Set up an automated `rsync` / SSH deploy script alongside GitHub `main` backup.
3. **Switch Aliyun ESA to Mainland China (After 8-Hour Sync Window)**:
   - Wait **8 hours** after receiving the ICP approval SMS so MIIT databases propagate.
   - Switch the ESA site's acceleration region to **Global (including Mainland China)**, verify NS records and automatic HTTPS certificate issuance (achieving 20–40 ms latency nationwide).
   - If WeChat previously cached an unverified-domain warning, tap **"申请恢复访问"** inside WeChat and submit the approved ICP number to clear it.
4. **Public Security Bureau (PSB / 公安联网备案) Filing Within 30 Days**:
   - Copy the auto-generated PSB filing data code from the cloud ICP order.
   - Submit at [beian.mps.gov.cn](https://beian.mps.gov.cn/) while keeping the site reachable.
   - Within 30 days of PSB approval, place the official police emblem icon in `public/assets/` and add the `X公网安备XXXXXXXXXXXXXX号` link (`https://beian.mps.gov.cn/#/query/webSearch?code=<number>`) beside the ICP number in the site footer.
