import Vision
import SwiftUI
typealias LocalState<T> = SwiftUI.State<T>

let names = ["Codex", "Antigravity", "Grok Bot"]
let shortNames = ["Codex", "AG", "Grok"]
let colors: [Color] = [.mint, Color(red: 0.66, green: 0.64, blue: 1.0), .orange]
let zone = TimeZone(identifier: "Asia/Shanghai")!

var bjCal: Calendar {
  var c = Calendar(identifier: .gregorian)
  c.timeZone = zone
  c.firstWeekday = 2 // Monday
  return c
}

func fmt(_ t: Double, _ pattern: String = "MM/dd HH:mm") -> String {
  let f = DateFormatter()
  f.timeZone = zone
  f.dateFormat = pattern
  return f.string(from: Date(timeIntervalSince1970: t))
}

func dayKey(_ d: Date) -> String {
  let c = bjCal.dateComponents([.year, .month, .day], from: d)
  return String(format: "%04d-%02d-%02d", c.year ?? 0, c.month ?? 0, c.day ?? 0)
}

func dayKey(_ t: Double) -> String {
  dayKey(Date(timeIntervalSince1970: t))
}

func countdown(_ seconds: Double) -> String {
  let n = Int(ceil(seconds / 60))
  if n <= 0 { return "已到点" }
  if n >= 1440 {
    let d = n / 1440
    let h = (n % 1440) / 60
    return h > 0 ? "\(d)天\(h)时" : "\(d)天"
  }
  return n >= 60 ? "\(n / 60)时\(n % 60)分" : "\(n)分钟"
}

struct Item: Codable {
  var label: String
  var left: Double?
  var end: Double?
  var day: Bool?
  var at: Double?
}

struct Feed: Codable {
  var rows: [Item]?
  var at: Double?
  var note: String
}

struct AutoNotice: Codable {
  var kind: String?
  var ts: Double
  var pub: Double?
  var day: Bool?
  var hasEnd: Bool?
  var title: String?
  var url: String?
  var source: String?
}

struct NoticeBatch: Codable {
  var ok: Bool
  var items: [AutoNotice]
}

struct PasteNotice: Codable {
  var ts: Double
  var day: Bool?
  var ok: Bool?
}

struct Edit: Identifiable { var id: Int }

struct CalEvent: Identifiable {
  let id: String
  let platform: Int
  let ts: Double
  let timeText: String
  let tag: String
  let detail: String
  let kind: String // "weekly", "projected", "temp"
  let url: String?
  let dismissKey: String?
  let isManualTemp: Bool
}

struct Board: View {
  @LocalState var data = (try? JSONDecoder().decode([Feed].self, from: UserDefaults.standard.data(forKey: "feeds") ?? Data())) ?? [
    Feed(note: ""), Feed(note: ""), Feed(note: "")
  ]
  @LocalState var now = Date().timeIntervalSince1970
  @LocalState var lastCheck = 0.0
  @LocalState var busy = false
  @LocalState var last = 0.0
  @LocalState var edit: Edit?
  @LocalState var label = "每周"
  @LocalState var amount = ""
  @LocalState var reset = Date()
  @LocalState var day = false
  @LocalState var extra = false
  @LocalState var announcements = (try? JSONDecoder().decode([Int: Double].self, from: UserDefaults.standard.data(forKey: "extra") ?? Data())) ?? [:]
  @LocalState var autoNotices = (try? JSONDecoder().decode([Int: [AutoNotice]].self, from: UserDefaults.standard.data(forKey: "autoNoticesV2") ?? Data())) ?? [:]
  @LocalState var dismissed = (try? JSONDecoder().decode(Set<String>.self, from: UserDefaults.standard.data(forKey: "dismissedNotices") ?? Data())) ?? []
  @LocalState var report = "追踪中…"
  @LocalState var loginBusy = false
  @LocalState var toast = ""
  @LocalState var pinned = false

  // Calendar UI state
  @LocalState var monthMode = false // false = 近4周跨月滚动, true = 标准月历
  @LocalState var pageOffset = 0    // weeks in 4-week mode, months in month mode
  @LocalState var selectedDay = dayKey(Date())

  var appHome: URL { FileManager.default.homeDirectoryForCurrentUser }

  func weekly(_ r: Item) -> Bool {
    r.label.contains("每周") || r.label.lowercased().contains("week") || r.label.contains("周额度")
  }

  func primaryWeekly(_ i: Int) -> Item? {
    data[i].rows?.first(where: { weekly($0) && (i != 1 || !$0.label.lowercased().contains("claude")) })
  }

  func fiveHourRow(_ i: Int) -> Item? {
    data[i].rows?.first(where: { ($0.label.contains("5 小时") || $0.label.contains("5小时")) && (i != 1 || !$0.label.lowercased().contains("claude")) })
  }

  func secondaryWeekly(_ i: Int) -> Item? {
    guard i == 1 else { return nil }
    return data[i].rows?.first(where: { weekly($0) && $0.label.lowercased().contains("claude") })
  }

  func activeBoosts() -> [(Int, AutoNotice)] {
    var out: [(Int, AutoNotice)] = []
    for i in 0..<3 {
      for n in autoNotices[i] ?? [] where (n.kind ?? "reset") == "boost" && n.ts > now {
        out.append((i, n))
      }
    }
    return out
  }

  func publish() {
    var result = [String: [String: Any]]()
    for (i, key) in ["C", "A", "G"].enumerated() {
      let f = data[i]
      guard let r = primaryWeekly(i), let n = r.left else { continue }
      result[key] = [
        "left": n,
        "at": f.at ?? 0,
        "untilTime": r.end ?? 4102444800,
        "day": r.day == true,
        "manual": r.at != nil,
        "failed": !f.note.isEmpty
      ]
    }
    try? JSONSerialization.data(withJSONObject: result)
      .write(to: appHome.appendingPathComponent("Library/Caches/com.user.aiquota.json"), options: .atomic)

    // Full snapshot for cross-AI router (ai-route) — local only, never committed to Git
    let keys = ["codex", "antigravity", "grok"]
    let clis = [
      appHome.appendingPathComponent(".local/bin/codex").path,
      appHome.appendingPathComponent(".local/bin/agy").path,
      appHome.appendingPathComponent(".local/bin/grok").path
    ]
    var platforms = [String: Any]()
    let cur = Date().timeIntervalSince1970
    for i in 0..<3 {
      let f = data[i]
      var p: [String: Any] = [
        "name": names[i],
        "cli": clis[i],
        "at": f.at ?? 0,
        "failed": !f.note.isEmpty,
        "note": f.note
      ]
      if let w = primaryWeekly(i) {
        var wd: [String: Any] = ["label": w.label, "dayOnly": w.day == true, "manual": w.at != nil]
        if let lv = w.left { wd["left"] = lv }
        if let ev = w.end { wd["end"] = ev }
        p["weekly"] = wd
      }
      if let s = fiveHourRow(i) {
        var sd: [String: Any] = ["label": s.label]
        if let lv = s.left { sd["left"] = lv }
        if let ev = s.end { sd["end"] = ev }
        p["short"] = sd
      }
      if let rows = f.rows {
        p["rows"] = rows.map { r -> [String: Any] in
          var d: [String: Any] = ["label": r.label]
          if let lv = r.left { d["left"] = lv }
          if let ev = r.end { d["end"] = ev }
          return d
        }
      }
      if let mt = announcements[i], mt > cur {
        p["tempReset"] = ["ts": mt, "dayOnly": false, "source": "手动预告", "title": "手动临时重置预告"]
      } else if let ar = (autoNotices[i] ?? []).first(where: { ($0.kind ?? "reset") == "reset" && $0.ts > cur }) {
        p["tempReset"] = [
          "ts": ar.ts, "dayOnly": ar.day == true,
          "source": ar.source ?? "全网追踪", "title": ar.title ?? "", "url": ar.url ?? ""
        ]
      }
      if let b = (autoNotices[i] ?? []).first(where: { ($0.kind ?? "reset") == "boost" && $0.ts > cur }) {
        p["boost"] = [
          "ts": b.ts, "pub": b.pub ?? cur, "hasEnd": b.hasEnd == true,
          "title": b.title ?? "限时额度翻倍/加量", "url": b.url ?? ""
        ]
      }
      platforms[keys[i]] = p
    }
    let full: [String: Any] = [
      "version": 1,
      "updatedAt": cur,
      "updatedAtBJ": fmt(cur, "yyyy-MM-dd HH:mm:ss"),
      "platforms": platforms
    ]
    try? JSONSerialization.data(withJSONObject: full, options: [.prettyPrinted, .sortedKeys])
      .write(to: appHome.appendingPathComponent("Library/Caches/com.user.aiquota-full.json"), options: .atomic)
  }

  func save() {
    publish()
    UserDefaults.standard.set(try? JSONEncoder().encode(autoNotices), forKey: "autoNoticesV2")
    UserDefaults.standard.set(try? JSONEncoder().encode(dismissed), forKey: "dismissedNotices")
    UserDefaults.standard.set(try? JSONEncoder().encode(data), forKey: "feeds")
    UserDefaults.standard.set(try? JSONEncoder().encode(announcements), forKey: "extra")
  }

  func showToast(_ msg: String) {
    toast = msg
    DispatchQueue.main.asyncAfter(deadline: .now() + 4.5) {
      if toast == msg { toast = "" }
    }
  }

  func grokImage() {
    guard let bytes = NSPasteboard.general.data(forType: .tiff) ?? NSPasteboard.general.data(forType: .png) else {
      showToast("请先复制 Grok Bot 用量页截图"); return
    }
    let req = VNRecognizeTextRequest()
    req.recognitionLanguages = ["zh-Hans", "en-US"]
    req.recognitionLevel = .accurate
    do { try VNImageRequestHandler(data: bytes).perform([req]) } catch { showToast("无法读取图片"); return }
    let text = (req.results ?? []).compactMap { $0.topCandidates(1).first?.string }.joined(separator: " ").replacingOccurrences(of: " ", with: "")
    func groups(_ pattern: String) -> [String] {
      guard let match = try? NSRegularExpression(pattern: pattern).firstMatch(in: text, range: NSRange(location: 0, length: (text as NSString).length)) else { return [] }
      return (1..<match.numberOfRanges).map { (text as NSString).substring(with: match.range(at: $0)) }
    }
    let x = groups(#"([0-9]{1,3}(?:\.[0-9]+)?)[%％][（(]占每周上限[）)].{0,6}[0-9]{1,2}月[0-9]{1,2}日.{1,3}?([0-9]{1,2})月([0-9]{1,2})日"#)
    guard x.count == 3, let v = Double(x[0]), v <= 100, let m = Int(x[1]), let d = Int(x[2]) else {
      showToast("未识别到「占每周上限」和周期日期，请手动补录"); return
    }
    guard let date = bjCal.nextDate(after: Date().addingTimeInterval(-86400), matching: DateComponents(month: m, day: d), matchingPolicy: .strict),
          date.timeIntervalSinceNow < 8 * 86400 else {
      showToast("截图周期可能已过，请核对"); return
    }
    amount = String(format: "%.2f", 100 - v); reset = date; day = true; label = "每周 · Premium"; extra = false; edit = Edit(id: 2)
  }

  func integrate() {
    let dir = appHome.appendingPathComponent(".hammerspoon")
    let file = dir.appendingPathComponent("QuickReturn.lua")
    let backup = dir.appendingPathComponent("QuickReturn.beforeQuota.lua.bak")
    do {
      let old = try Data(contentsOf: file)
      let new = try Data(contentsOf: Bundle.main.url(forResource: "QuickReturn", withExtension: "lua")!)
      if old != new {
        let base = try Data(contentsOf: Bundle.main.url(forResource: "Original", withExtension: "lua")!)
        guard base == old else { showToast("视图已有其他修改，未覆盖"); return }
        if !FileManager.default.fileExists(atPath: backup.path) { try old.write(to: backup, options: .withoutOverwriting) }
        guard try Data(contentsOf: backup) == old else { showToast("备份不一致，未覆盖"); return }
        try new.write(to: file, options: .atomic)
      }
      showToast("已合并视图 · Hammerspoon 重载配置后生效")
      NSWorkspace.shared.open(URL(fileURLWithPath: "/Applications/Hammerspoon.app"))
    } catch { showToast("视图写入失败，请检查权限") }
  }

  func login() {
    loginBusy = true
    let exe = appHome.appendingPathComponent(".local/bin/grok")
    DispatchQueue.global().async {
      let p = Process(); p.executableURL = exe; p.arguments = ["login", "--oauth"]
      p.standardOutput = FileHandle.nullDevice; p.standardError = FileHandle.nullDevice
      var ok = false
      do { try p.run(); p.waitUntilExit(); ok = p.terminationStatus == 0 } catch {}
      let success = ok
      DispatchQueue.main.async {
        loginBusy = false
        showToast(success ? "Grok 已授权，正在刷新" : "登录未完成，请检查浏览器和网络")
        if success { sync() }
      }
    }
  }

  func notice(_ input: String? = nil) {
    DispatchQueue.global().async {
      let p = Process(), pipe = Pipe()
      p.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
      p.arguments = [Bundle.main.path(forResource: "notices", ofType: "py")!] + (input == nil ? [] : ["paste"])
      p.standardOutput = pipe; p.standardError = FileHandle.nullDevice
      let stdin = Pipe(); p.standardInput = stdin
      do {
        try p.run()
        if let s = input { stdin.fileHandleForWriting.write(Data(s.prefix(8000).utf8)) }
        stdin.fileHandleForWriting.closeFile()
        let raw = pipe.fileHandleForReading.readDataToEndOfFile()
        if input != nil {
          let a = try JSONDecoder().decode([PasteNotice].self, from: raw)
          DispatchQueue.main.async {
            let ids = a.indices.filter { a[$0].ts > 0 }
            guard ids.count == 1, let i = ids.first else {
              showToast("未识别到含平台与重置时间的预告，可手动补录"); return
            }
            extra = true; day = a[i].day ?? false; reset = Date(timeIntervalSince1970: a[i].ts); edit = Edit(id: i)
          }
        } else {
          let batches = try JSONDecoder().decode([NoticeBatch].self, from: raw)
          DispatchQueue.main.async {
            let cur = Date().timeIntervalSince1970
            for i in batches.indices {
              if batches[i].ok {
                let kept = batches[i].items.filter { n in
                  let k = "\(i):\(n.kind ?? "reset"):\(Int(n.ts))"
                  return n.ts > cur && !dismissed.contains(k)
                }
                autoNotices[i] = kept.isEmpty ? nil : kept
              } else if let prev = autoNotices[i] {
                let live = prev.filter { $0.ts > cur }
                autoNotices[i] = live.isEmpty ? nil : live
              }
            }
            report = "全网追踪 \(batches.filter { $0.ok }.count)/3"
            save()
          }
        }
      } catch { DispatchQueue.main.async { report = "预告检查失败" } }
    }
  }

  func sync() {
    guard !busy else { return }
    busy = true; last = Date().timeIntervalSince1970
    DispatchQueue.global().async {
      let p = Process(), pipe = Pipe()
      p.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
      p.arguments = [Bundle.main.path(forResource: "read", ofType: "py")!]
      p.standardOutput = pipe; p.standardError = FileHandle.nullDevice
      var result = [Feed](repeating: Feed(note: "无法启动查询"), count: 3)
      do {
        try p.run()
        let b = pipe.fileHandleForReading.readDataToEndOfFile()
        result = try JSONDecoder().decode([Feed].self, from: b)
      } catch {}
      let got = result
      DispatchQueue.main.async {
        for i in 0..<3 {
          if got[i].rows != nil && (got[i].at ?? 0) >= (data[i].at ?? 0) { data[i] = got[i] }
          else { data[i].note = got[i].note }
        }
        busy = false; now = Date().timeIntervalSince1970; save()
      }
    }
  }

  // Next upcoming weekly or temporary reset
  var nextSummary: (String, Color)? {
    var list: [(Double, String, Color)] = []
    for i in 0..<3 {
      if let r = primaryWeekly(i), let t = r.end, t > now, r.day != true {
        list.append((t, "\(shortNames[i]) \(fmt(t, "MM/dd HH:mm")) · \(countdown(t - now))后", colors[i]))
      }
      if let t = announcements[i], t > now {
        list.append((t, "⚡\(shortNames[i]) \(fmt(t, "MM/dd HH:mm")) · \(countdown(t - now))后", .cyan))
      }
      for n in autoNotices[i] ?? [] where (n.kind ?? "reset") == "reset" && n.ts > now && n.day != true {
        if let m = announcements[i], abs(m - n.ts) < 7200 { continue }
        list.append((n.ts, "⚡\(shortNames[i]) \(fmt(n.ts, "MM/dd HH:mm")) · \(countdown(n.ts - now))后", .cyan))
      }
    }
    guard let x = list.min(by: { $0.0 < $1.0 }) else { return nil }
    return (x.1, x.2)
  }

  // Calendar events grouped by yyyy-MM-dd
  var calendarEvents: [String: [CalEvent]] {
    var map: [String: [CalEvent]] = [:]
    func add(_ ev: CalEvent) {
      map[dayKey(ev.ts), default: []].append(ev)
    }

    for i in 0..<3 {
      // Actual weekly reset + projected next 3 weekly cycles
      if let r = primaryWeekly(i), let t = r.end {
        let timeStr = r.day == true ? "全天" : fmt(t, "HH:mm")
        let leftStr = r.left.map { String(format: "当前剩 %.1f%%", $0) } ?? ""
        add(CalEvent(
          id: "w-\(i)-\(Int(t))",
          platform: i, ts: t, timeText: timeStr,
          tag: "\(shortNames[i]) \(timeStr)",
          detail: "\(names[i]) · 每周重置" + (leftStr.isEmpty ? "" : "（\(leftStr)）"),
          kind: "weekly", url: nil, dismissKey: nil, isManualTemp: false
        ))
        // Project +7d, +14d, +21d, +28d so rolling/month calendars visualize recurring rhythm
        for step in 1...4 {
          let pt = t + Double(step * 7 * 86400)
          add(CalEvent(
            id: "p-\(i)-\(step)-\(Int(pt))",
            platform: i, ts: pt, timeText: timeStr,
            tag: "\(shortNames[i]) \(timeStr)",
            detail: "\(names[i]) · 预计下周期重置（按 7 天推算）",
            kind: "projected", url: nil, dismissKey: nil, isManualTemp: false
          ))
        }
      }

      // Manual temporary reset
      if let t = announcements[i], t > now - 86400 {
        let timeStr = fmt(t, "HH:mm")
        add(CalEvent(
          id: "m-\(i)-\(Int(t))",
          platform: i, ts: t, timeText: timeStr,
          tag: "⚡\(shortNames[i]) \(timeStr)",
          detail: "\(names[i]) · 手动临时重置预告",
          kind: "temp", url: nil, dismissKey: nil, isManualTemp: true
        ))
      }

      // Auto-detected temporary resets
      for n in autoNotices[i] ?? [] where (n.kind ?? "reset") == "reset" && n.ts > now - 86400 {
        if let m = announcements[i], abs(m - n.ts) < 7200 { continue }
        let timeStr = n.day == true ? "待核实" : fmt(n.ts, "HH:mm")
        let titlePart = (n.title?.isEmpty == false) ? " · \(n.title!)" : ""
        add(CalEvent(
          id: "a-\(i)-\(Int(n.ts))",
          platform: i, ts: n.ts, timeText: timeStr,
          tag: "⚡\(shortNames[i]) \(timeStr)",
          detail: "\(names[i]) · \(n.source ?? "全网追踪")\(titlePart)",
          kind: "temp",
          url: n.url,
          dismissKey: "\(i):reset:\(Int(n.ts))",
          isManualTemp: false
        ))
      }
    }

    for k in map.keys {
      map[k]?.sort { a, b in
        let rank: (String) -> Int = { $0 == "temp" ? 0 : ($0 == "weekly" ? 1 : 2) }
        if rank(a.kind) != rank(b.kind) { return rank(a.kind) < rank(b.kind) }
        return a.ts < b.ts
      }
    }
    return map
  }

  // Generate calendar grid dates (Monday-first)
  var calendarDates: [Date] {
    let todayStart = bjCal.startOfDay(for: Date(timeIntervalSince1970: now))
    if !monthMode {
      // Rolling 4 weeks starting from Monday of (current week + pageOffset)
      let wd = bjCal.component(.weekday, from: todayStart) // Sun=1, Mon=2..Sat=7
      let offsetToMon = (wd + 5) % 7
      let thisMonday = bjCal.date(byAdding: .day, value: -offsetToMon + pageOffset * 7, to: todayStart)!
      return (0..<28).compactMap { bjCal.date(byAdding: .day, value: $0, to: thisMonday) }
    } else {
      // Standard month grid (5 or 6 weeks)
      let comps = bjCal.dateComponents([.year, .month], from: todayStart)
      let firstOfThisMonth = bjCal.date(from: comps)!
      let targetMonth = bjCal.date(byAdding: .month, value: pageOffset, to: firstOfThisMonth)!
      let wd = bjCal.component(.weekday, from: targetMonth)
      let lead = (wd + 5) % 7
      let range = bjCal.range(of: .day, in: .month, for: targetMonth)!
      let totalCells = ((lead + range.count + 6) / 7) * 7
      let gridStart = bjCal.date(byAdding: .day, value: -lead, to: targetMonth)!
      return (0..<totalCells).compactMap { bjCal.date(byAdding: .day, value: $0, to: gridStart) }
    }
  }

  var activeMonthForDimming: Int? {
    guard monthMode else { return nil }
    let todayStart = bjCal.startOfDay(for: Date(timeIntervalSince1970: now))
    let comps = bjCal.dateComponents([.year, .month], from: todayStart)
    let targetMonth = bjCal.date(byAdding: .month, value: pageOffset, to: bjCal.date(from: comps)!)!
    return bjCal.component(.month, from: targetMonth)
  }

  var calendarTitle: String {
    let dates = calendarDates
    guard let first = dates.first, let last = dates.last else { return "" }
    if monthMode {
      let mid = dates[dates.count / 2]
      return fmt(mid.timeIntervalSince1970, "yyyy年M月")
    }
    let fM = bjCal.component(.month, from: first)
    let lM = bjCal.component(.month, from: last)
    if fM == lM {
      return fmt(first.timeIntervalSince1970, "yyyy年M月") + " · 近4周"
    }
    return "\(fmt(first.timeIntervalSince1970, "M/d")) – \(fmt(last.timeIntervalSince1970, "M/d"))"
  }

  func compactCard(_ i: Int) -> some View {
    let f = data[i]
    let r = primaryWeekly(i)
    let h5 = fiveHourRow(i)
    let sec = secondaryWeekly(i)
    let boost = (autoNotices[i] ?? []).first(where: { ($0.kind ?? "reset") == "boost" && $0.ts > now })
    let t = r?.end ?? Double.infinity
    let expired = t <= now
    let age = now - (r?.at ?? f.at ?? 0)
    let stale = r?.at != nil || age > 4500 || (r?.at == nil && !f.note.isEmpty)
    let accent: Color = expired || stale ? .gray : ((r?.left ?? 100) <= 10 ? .red : colors[i])
    let has5h = h5?.left != nil
    let h5Expired = (h5?.end ?? Double.infinity) <= now
    let barVal: Double = has5h ? (h5Expired ? 0 : (h5?.left ?? 0)) : (expired ? 0 : (r?.left ?? 0))
    let barColor: Color = has5h
      ? ((h5Expired || stale) ? .gray : (barVal <= 10 ? .red : colors[i]))
      : accent

    return VStack(alignment: .leading, spacing: 7) {
      HStack(spacing: 5) {
        Circle().fill(colors[i]).frame(width: 7, height: 7)
        Text(names[i]).font(.system(size: 13, weight: .semibold)).lineLimit(1)
        Spacer(minLength: 2)
        if let b = boost {
          let fallback = ["https://developers.openai.com/codex/changelog/", "https://antigravity.google/docs/changelog/", "https://docs.x.ai/docs/release-notes"][i]
          Link(destination: URL(string: b.url ?? fallback) ?? URL(string: fallback)!) {
            Text("2x福利")
              .font(.system(size: 9.5, weight: .bold))
              .padding(.horizontal, 5).padding(.vertical, 1.5)
              .background(Color.mint.opacity(0.22), in: Capsule())
              .foregroundStyle(.mint)
          }.help(b.title ?? "限时额度翻倍/加量")
        }
      }

      HStack(alignment: .firstTextBaseline) {
        if let v = r?.left, !expired {
          Text(v >= 99.95 ? "100%" : String(format: "%.1f%%", v))
            .font(.system(size: 22, weight: .bold, design: .rounded))
            .foregroundStyle(accent)
            .monospacedDigit()
        } else {
          Text(busy ? "…" : "—")
            .font(.system(size: 22, weight: .bold, design: .rounded))
            .foregroundStyle(.secondary)
        }
        Spacer(minLength: 4)
        VStack(alignment: .trailing, spacing: 1) {
          if let endT = r?.end {
            Text(fmt(endT, r?.day == true ? "MM/dd" : "MM/dd HH:mm"))
              .font(.system(size: 10.5, weight: .medium))
              .monospacedDigit()
            Text(r?.day == true ? (expired ? "已到日" : "时刻未知") : countdown(endT - now))
              .font(.system(size: 10))
              .foregroundStyle(.secondary)
          } else {
            Text("待同步").font(.system(size: 10.5)).foregroundStyle(.secondary)
          }
        }
      }

      VStack(alignment: .leading, spacing: 4) {
        ProgressView(value: barVal, total: 100)
          .tint(barColor)
          .scaleEffect(x: 1, y: 0.72, anchor: .center)

        // Compact single-line bar legend: 5h bucket (or weekly-only for Grok) / secondary / error
        HStack(spacing: 4) {
          if !f.note.isEmpty {
            Text(f.note).foregroundStyle(.orange).lineLimit(1)
          } else if let h = h5, let lv = h.left {
            let ht = h.end.map { fmt($0, "HH:mm") } ?? ""
            Text(h5Expired ? "5h 待复核" : ("5h \(Int(round(lv)))%" + (ht.isEmpty ? "" : " · \(ht)")))
              .foregroundStyle((!h5Expired && lv <= 10) ? .red : .secondary)
            if let s = sec, let sv = s.left {
              Spacer(minLength: 2)
              Text("C/G \(Int(round(sv)))%").foregroundStyle(.secondary)
            }
          } else if i == 2 {
            Text("仅周额度 · Premium").foregroundStyle(.secondary)
          } else {
            Text("仅周额度").foregroundStyle(.secondary)
          }
        }
        .font(.system(size: 10.5))
        .monospacedDigit()
        .lineLimit(1)
      }
    }
    .padding(.horizontal, 11).padding(.vertical, 10)
    .frame(maxWidth: .infinity, alignment: .leading)
    .background(Color.white.opacity(0.055), in: RoundedRectangle(cornerRadius: 12))
    .overlay(
      RoundedRectangle(cornerRadius: 12)
        .strokeBorder(colors[i].opacity(0.22), lineWidth: 1)
    )
    .contentShape(RoundedRectangle(cornerRadius: 12))
    .onTapGesture {
      // Clicking a card jumps calendar selection to that platform's next weekly reset day
      if let endT = r?.end {
        selectedDay = dayKey(endT)
      }
    }
    .contextMenu {
      Button("手动补录 \(names[i])") {
        label = r?.label ?? "每周"; amount = ""; day = false; extra = false; reset = Date().addingTimeInterval(3600); edit = Edit(id: i)
      }
      if i == 2 {
        Button("粘贴 Grok 截图") { grokImage() }
        Button("Grok CLI 登录") { login() }
      }
    }
  }

  func eventPill(_ ev: CalEvent) -> some View {
    let c: Color = ev.kind == "temp" ? .cyan : colors[ev.platform]
    let isProj = ev.kind == "projected"
    let bg: Color = c.opacity(isProj ? 0.11 : 0.24)
    let fg: Color = isProj ? c.opacity(0.75) : c
    return Text(ev.tag)
      .font(.system(size: 9.5, weight: isProj ? .regular : .semibold))
      .lineLimit(1)
      .minimumScaleFactor(0.85)
      .monospacedDigit()
      .padding(.horizontal, 3.5).padding(.vertical, 1.5)
      .frame(maxWidth: .infinity, alignment: .leading)
      .background(bg, in: RoundedRectangle(cornerRadius: 4))
      .foregroundStyle(fg)
  }

  func calendarCell(_ date: Date, events: [CalEvent]) -> some View {
    let key = dayKey(date)
    let isToday = key == dayKey(now)
    let isSel = key == selectedDay
    let dayNum = bjCal.component(.day, from: date)
    let monNum = bjCal.component(.month, from: date)
    let dimmed = activeMonthForDimming != nil && monNum != activeMonthForDimming
    let visibleEvents = Array(events.prefix(2))
    let extraCount = max(0, events.count - 2)
    let numColor: Color = isToday ? .mint : (dimmed ? Color.secondary.opacity(0.45) : Color.primary.opacity(0.9))
    let fillColor: Color = isSel ? Color.white.opacity(0.11) : (isToday ? Color.mint.opacity(0.07) : Color.white.opacity(0.03))
    let strokeColor: Color = isSel ? Color.white.opacity(0.45) : (isToday ? Color.mint.opacity(0.55) : Color.white.opacity(0.06))
    let lineW: CGFloat = (isSel || isToday) ? 1.2 : 0.7

    return VStack(alignment: .leading, spacing: 3) {
      HStack(spacing: 2) {
        Text(dayNum == 1 ? "\(monNum)/1" : "\(dayNum)")
          .font(.system(size: 11, weight: (isToday || dayNum == 1) ? .bold : .medium, design: .rounded))
          .foregroundStyle(numColor)
        Spacer(minLength: 0)
        if isToday {
          Text("今")
            .font(.system(size: 9, weight: .bold))
            .foregroundStyle(Color.black)
            .padding(.horizontal, 4).padding(.vertical, 0.5)
            .background(Color.mint, in: Capsule())
        } else if extraCount > 0 {
          Text("+\(extraCount)")
            .font(.system(size: 9))
            .foregroundStyle(Color.secondary)
        }
      }

      VStack(alignment: .leading, spacing: 2) {
        ForEach(visibleEvents) { ev in
          eventPill(ev)
        }
      }
      Spacer(minLength: 0)
    }
    .padding(5)
    .frame(height: 60, alignment: .topLeading)
    .background(RoundedRectangle(cornerRadius: 8).fill(fillColor))
    .overlay(RoundedRectangle(cornerRadius: 8).strokeBorder(strokeColor, lineWidth: lineW))
    .opacity(dimmed ? 0.55 : 1)
    .contentShape(RoundedRectangle(cornerRadius: 8))
    .onTapGesture { selectedDay = key }
  }

  func selectedDayDate() -> Date {
    let parts = selectedDay.split(separator: "-").compactMap { Int($0) }
    if parts.count == 3, let d = bjCal.date(from: DateComponents(year: parts[0], month: parts[1], day: parts[2], hour: 9)) {
      return d
    }
    return Date(timeIntervalSince1970: now)
  }

  func weekdayCN(_ date: Date) -> String {
    let idx = bjCal.component(.weekday, from: date) // 1=Sun..7=Sat
    return ["", "周日", "周一", "周二", "周三", "周四", "周五", "周六"][idx]
  }

  var body: some View {
    let evMap = calendarEvents
    let selEvents = evMap[selectedDay] ?? []
    let selDate = selectedDayDate()
    let boosts = activeBoosts()

    VStack(alignment: .leading, spacing: 11) {
      // 1. Streamlined Top Bar
      HStack(spacing: 8) {
        Text("AI 额度")
          .font(.system(size: 19, weight: .bold))
        if let nxt = nextSummary {
          HStack(spacing: 5) {
            Circle().fill(nxt.1).frame(width: 6, height: 6)
            Text("下次  \(nxt.0)")
              .font(.system(size: 11.5, weight: .medium))
              .monospacedDigit()
          }
          .padding(.horizontal, 9).padding(.vertical, 4)
          .background(nxt.1.opacity(0.14), in: Capsule())
          .foregroundStyle(nxt.1)
        }
        Spacer()
        Button {
          sync()
          notice()
        } label: {
          Image(systemName: busy ? "arrow.triangle.2.circlepath.circle.fill" : "arrow.clockwise")
        }
        .buttonStyle(.borderless)
        .disabled(busy)
        .keyboardShortcut("r")
        .help("立即刷新额度与预告 (⌘R)")

        Button {
          if let w = NSApp.keyWindow {
            pinned = (w.level != .floating)
            w.level = pinned ? .floating : .normal
          }
        } label: {
          Image(systemName: pinned ? "pin.fill" : "pin")
            .foregroundStyle(pinned ? .mint : .primary)
        }
        .buttonStyle(.borderless)
        .help("切换窗口置顶")

        Menu {
          Button("粘贴临时重置预告") { notice(NSPasteboard.general.string(forType: .string) ?? "") }
          Button("粘贴 Grok 截图识别") { grokImage() }
          Divider()
          Menu("手动补录") {
            ForEach(0..<3, id: \.self) { i in
              Button(names[i]) {
                label = primaryWeekly(i)?.label ?? "每周"
                amount = ""; day = false; extra = false
                reset = Date().addingTimeInterval(3600)
                edit = Edit(id: i)
              }
            }
          }
          Button("合并到「视图」悬浮窗") { integrate() }
          if data[2].note.contains("登录") {
            Button(loginBusy ? "Grok 授权中…" : "登录 Grok CLI") { login() }.disabled(loginBusy)
          }
        } label: {
          Image(systemName: "ellipsis.circle")
        }
        .menuStyle(.borderlessButton)
        .frame(width: 22)
        .help("更多操作")
      }

      if !toast.isEmpty {
        Text(toast)
          .font(.caption)
          .foregroundStyle(.orange)
          .padding(.horizontal, 9).padding(.vertical, 4)
          .background(Color.orange.opacity(0.12), in: RoundedRectangle(cornerRadius: 7))
      }

      // 2. Compact 3-Column Platform Summary Cards
      HStack(spacing: 8) {
        ForEach(0..<3, id: \.self) { i in
          compactCard(i)
        }
      }

      // 3. Reset Calendar Panel
      VStack(alignment: .leading, spacing: 8) {
        HStack(spacing: 8) {
          Text(calendarTitle)
            .font(.system(size: 13.5, weight: .semibold))
          Spacer()

          // Compact color legend
          HStack(spacing: 7) {
            ForEach(0..<3, id: \.self) { i in
              HStack(spacing: 3) {
                Circle().fill(colors[i]).frame(width: 5.5, height: 5.5)
                Text(shortNames[i]).font(.system(size: 10)).foregroundStyle(.secondary)
              }
            }
            HStack(spacing: 2) {
              Text("⚡").font(.system(size: 9))
              Text("临时").font(.system(size: 10)).foregroundStyle(.cyan)
            }
          }

          Picker("", selection: $monthMode) {
            Text("4周").tag(false)
            Text("月历").tag(true)
          }
          .pickerStyle(.segmented)
          .frame(width: 82)
          .controlSize(.small)
          .onChange(of: monthMode) { _, _ in pageOffset = 0 }

          HStack(spacing: 2) {
            Button { pageOffset -= 1 } label: { Image(systemName: "chevron.left") }.buttonStyle(.borderless)
            Button("今") { pageOffset = 0; selectedDay = dayKey(now) }
              .font(.system(size: 10.5, weight: .medium))
              .buttonStyle(.borderless)
              .padding(.horizontal, 4)
            Button { pageOffset += 1 } label: { Image(systemName: "chevron.right") }.buttonStyle(.borderless)
          }
        }

        // Weekday header (Mon - Sun)
        let cols = Array(repeating: GridItem(.flexible(), spacing: 5), count: 7)
        LazyVGrid(columns: cols, spacing: 5) {
          ForEach(["一", "二", "三", "四", "五", "六", "日"], id: \.self) { w in
            Text(w)
              .font(.system(size: 10.5, weight: .medium))
              .foregroundStyle(.secondary)
              .frame(maxWidth: .infinity)
          }
        }

        // Calendar grid
        LazyVGrid(columns: cols, spacing: 5) {
          ForEach(calendarDates, id: \.self) { date in
            calendarCell(date, events: evMap[dayKey(date)] ?? [])
          }
        }

        // Selected day details strip
        VStack(alignment: .leading, spacing: 5) {
          HStack {
            Text("\(fmt(selDate.timeIntervalSince1970, "M月d日")) \(weekdayCN(selDate))")
              .font(.system(size: 11.5, weight: .semibold))
            Spacer()
            Menu("+ 记一条临时重置") {
              ForEach(0..<3, id: \.self) { i in
                Button(names[i]) {
                  extra = true; day = false; reset = selDate; edit = Edit(id: i)
                }
              }
            }
            .menuStyle(.borderlessButton)
            .font(.system(size: 10.5))
            .foregroundStyle(.secondary)
            .fixedSize()
          }

          if selEvents.isEmpty {
            Text("当天暂无重置事件（实色为当前周期，淡色为后续推算）")
              .font(.system(size: 11))
              .foregroundStyle(.secondary)
          } else {
            ForEach(selEvents) { ev in
              let c: Color = ev.kind == "temp" ? .cyan : colors[ev.platform]
              HStack(spacing: 6) {
                Circle().fill(c.opacity(ev.kind == "projected" ? 0.55 : 1)).frame(width: 6, height: 6)
                Text(ev.timeText)
                  .font(.system(size: 11, weight: .semibold))
                  .monospacedDigit()
                  .foregroundStyle(c)
                if let u = ev.url, let url = URL(string: u) {
                  Link(ev.detail, destination: url)
                    .font(.system(size: 11))
                    .lineLimit(1)
                } else {
                  Text(ev.detail)
                    .font(.system(size: 11))
                    .foregroundStyle(ev.kind == "projected" ? .secondary : .primary)
                    .lineLimit(1)
                }
                Spacer(minLength: 4)
                if ev.ts > now && ev.kind != "projected" {
                  Text(countdown(ev.ts - now) + "后")
                    .font(.system(size: 10.5))
                    .foregroundStyle(.secondary)
                    .monospacedDigit()
                }
                if ev.isManualTemp {
                  Button("移除") { announcements[ev.platform] = nil; save() }
                    .font(.system(size: 10.5)).buttonStyle(.borderless).foregroundStyle(.secondary)
                } else if let dk = ev.dismissKey {
                  Button("移除") {
                    dismissed.insert(dk)
                    autoNotices[ev.platform] = (autoNotices[ev.platform] ?? []).filter { "\($0.kind ?? "reset"):\(Int($0.ts))" != dk.split(separator: ":").dropFirst().joined(separator: ":") }
                    save()
                  }
                  .font(.system(size: 10.5)).buttonStyle(.borderless).foregroundStyle(.secondary)
                }
              }
            }
          }
        }
        .padding(.horizontal, 10).padding(.vertical, 8)
        .background(Color.white.opacity(0.045), in: RoundedRectangle(cornerRadius: 9))
      }
      .padding(11)
      .background(Color.white.opacity(0.04), in: RoundedRectangle(cornerRadius: 13))

      // 4. Compact Active Boost Banner (only shown when a platform has 2x/bonus quota active)
      if !boosts.isEmpty {
        VStack(alignment: .leading, spacing: 4) {
          ForEach(boosts, id: \.1.ts) { (i, b) in
            let fallback = ["https://developers.openai.com/codex/changelog/", "https://antigravity.google/docs/changelog/", "https://docs.x.ai/docs/release-notes"][i]
            HStack(spacing: 6) {
              Text("限时福利")
                .font(.system(size: 10, weight: .bold))
                .padding(.horizontal, 6).padding(.vertical, 2)
                .background(Color.mint.opacity(0.2), in: Capsule())
                .foregroundStyle(.mint)
              Link("\(names[i]) · \(b.title ?? "额度翻倍/加量")", destination: URL(string: b.url ?? fallback) ?? URL(string: fallback)!)
                .font(.system(size: 11))
                .lineLimit(1)
              Spacer(minLength: 4)
              Button("×") {
                dismissed.insert("\(i):boost:\(Int(b.ts))")
                autoNotices[i] = (autoNotices[i] ?? []).filter { $0.ts != b.ts || $0.kind != b.kind }
                save()
              }
              .buttonStyle(.borderless)
              .foregroundStyle(.secondary)
            }
          }
        }
        .padding(.horizontal, 10).padding(.vertical, 7)
        .background(Color.mint.opacity(0.08), in: RoundedRectangle(cornerRadius: 9))
      }

      // 5. Minimal Footer
      HStack {
        Text("北京 \(fmt(now, "MM/dd HH:mm"))")
        Spacer()
        Text("\(report) · 每小时同步 · 实色当前/淡色推算")
      }
      .font(.system(size: 10.5))
      .foregroundStyle(.secondary)
    }
    .padding(16)
    .frame(minWidth: 610, idealWidth: 640, minHeight: 600)
    .preferredColorScheme(.dark)
    .onAppear {
      publish(); sync(); lastCheck = now; notice()
      selectedDay = dayKey(now)
    }
    .onReceive(Timer.publish(every: 10, on: .main, in: .common).autoconnect()) { d in
      let previous = now; now = d.timeIntervalSince1970
      let due = (data.flatMap { $0.rows ?? [] }.compactMap { $0.end }
        + Array(announcements.values)
        + autoNotices.values.flatMap { $0 }.filter { ($0.kind ?? "reset") == "reset" }.map { $0.ts }
      ).contains { $0 > previous && $0 <= now }
      if due || now - last >= 3600 { sync() }
      if now - lastCheck >= 3600 { lastCheck = now; notice() }
    }
    .sheet(item: $edit) { e in
      VStack(alignment: .leading, spacing: 14) {
        Text(names[e.id]).font(.title3.bold())
        Toggle("临时重置预告（独立于常规周期）", isOn: $extra)
        if !extra {
          TextField("周期或模型", text: $label)
          TextField("剩余百分比，可留空", text: $amount)
          Toggle("只知道日期", isOn: $day)
        }
        DatePicker("重置时间（北京）", selection: $reset, displayedComponents: day && !extra ? [.date] : [.date, .hourAndMinute])
          .environment(\.timeZone, zone)
        Text(extra ? "到点后自动重新查询账户，不自动填满余额。" : "保存为该账户的手动快照，下次成功查询会覆盖。")
          .font(.caption).foregroundStyle(.secondary)
        HStack {
          Spacer()
          Button("取消") { edit = nil }
          Button("保存") {
            if extra { announcements[e.id] = reset.timeIntervalSince1970 }
            else {
              let t = (day ? bjCal.startOfDay(for: reset) : reset).timeIntervalSince1970
              let a = Date().timeIntervalSince1970
              data[e.id] = Feed(rows: [Item(label: label, left: Double(amount), end: t, day: day, at: a)], at: a, note: "")
            }
            save(); edit = nil
          }
          .disabled((reset <= Date() && (!day || extra)) || (!extra && (label.isEmpty || (!amount.isEmpty && !(0...100).contains(Double(amount) ?? -1)))))
        }
      }.padding(22).frame(width: 390)
    }
  }
}

@main struct Quota: App {
  var body: some Scene {
    Window("AI 额度日历", id: "main") { Board() }
      .defaultSize(width: 640, height: 650)
  }
}
