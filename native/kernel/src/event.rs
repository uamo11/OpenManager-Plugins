use std::fmt::Write;

pub const OPEN: u32 = 1;
pub const UNLINK: u32 = 2;
pub const RMDIR: u32 = 3;
pub const MKDIR: u32 = 4;
pub const RENAME: u32 = 5;
pub const CHMOD: u32 = 6;
pub const CONNECT: u32 = 7;
pub const SENDTO: u32 = 8;
pub const BIND: u32 = 9;
pub const CRED: u32 = 10;
pub const EXEC: u32 = 11;
pub const FORK: u32 = 12;
pub const EXIT: u32 = 13;

/// The same as in om.bpf.c. Those with one text arrive without the last one.
#[derive(Clone)]
pub struct Event {
    pub ns: u64,
    pub pid: u32,
    pub tid: u32,
    pub uid: u32,
    pub kind: u32,
    pub a: u64,
    pub b: u64,
    pub comm: String,
    pub raw: Vec<u8>,
    pub text2: String,
}

fn text(b: &[u8]) -> String {
    let end = b.iter().position(|c| *c == 0).unwrap_or(b.len());
    String::from_utf8_lossy(&b[..end]).into_owned()
}

impl Event {
    pub fn parse(b: &[u8]) -> Option<Event> {
        let u32_at = |i: usize| Some(u32::from_ne_bytes(b.get(i..i + 4)?.try_into().ok()?));
        let u64_at = |i: usize| Some(u64::from_ne_bytes(b.get(i..i + 8)?.try_into().ok()?));
        let kind = u32_at(20)?;
        Some(Event {
            ns: u64_at(0)?,
            pid: u32_at(8)?,
            tid: u32_at(12)?,
            uid: u32_at(16)?,
            kind,
            a: u64_at(24)?,
            b: u64_at(32)?,
            comm: text(b.get(40..56)?),
            raw: b.get(56..312)?.to_vec(),
            // The perf buffer rounds sizes up, so only a rename is known to have a second text.
            text2: if kind == RENAME { b.get(312..568).map(text).unwrap_or_default() } else { String::new() },
        })
    }

    pub fn path(&self) -> String {
        text(&self.raw)
    }

    /// (family, address, port) of a connect, sendto or bind.
    pub fn address(&self) -> Option<(&'static str, String, u16)> {
        let r = &self.raw;
        let port = u16::from_be_bytes([r[2], r[3]]);
        match u16::from_ne_bytes([r[0], r[1]]) {
            2 => Some(("ipv4", std::net::Ipv4Addr::new(r[4], r[5], r[6], r[7]).to_string(), port)),
            10 => {
                let ip: [u8; 16] = r[8..24].try_into().ok()?;
                Some(("ipv6", std::net::Ipv6Addr::from(ip).to_string(), port))
            }
            1 => {
                let len = (self.a as usize).clamp(2, 110);
                let name = &r[2..len];
                Some(("unix", if name.first() == Some(&0) { format!("@{}", text(&name[1..])) } else { text(name) }, 0))
            }
            _ => None,
        }
    }

    pub fn to_json(&self) -> String {
        let mut s = format!(
            "{{\"ns\":{},\"pid\":{},\"tid\":{},\"uid\":{},\"thread\":{},\"kind\":\"{}\"",
            self.ns, self.pid, self.tid, self.uid, quote(&self.comm), name(self.kind)
        );
        let _ = match self.kind {
            OPEN => {
                let mode = ["read", "write", "read_write", "path"][(self.a & 3) as usize];
                write!(s, ",\"path\":{},\"mode\":\"{mode}\",\"create\":{}", quote(&self.path()), self.a as i32 & libc::O_CREAT != 0)
            }
            MKDIR | CHMOD => write!(s, ",\"path\":{},\"permissions\":\"{:o}\"", quote(&self.path()), self.a & 0o7777),
            RENAME => write!(s, ",\"path\":{},\"to\":{}", quote(&self.path()), quote(&self.text2)),
            CONNECT | SENDTO | BIND => match self.address() {
                Some((family, address, port)) => write!(s, ",\"family\":\"{family}\",\"address\":{},\"port\":{port}", quote(&address)),
                None => write!(s, ",\"family\":\"{}\"", u16::from_ne_bytes([self.raw[0], self.raw[1]])),
            },
            CRED => write!(s, ",\"to_uid\":{},\"to_euid\":{}", self.a, self.b),
            FORK => write!(s, ",\"child\":{}", self.a),
            EXIT => Ok(()),
            _ => write!(s, ",\"path\":{}", quote(&self.path())),
        };
        s.push('}');
        s
    }
}

/// How often an app called a method of another one through Binder.
pub struct Call {
    pub uid: u32,
    pub code: u32,
    pub interface: String,
    pub count: u64,
}

impl Call {
    pub fn parse(key: &[u8; 136], count: u64) -> Call {
        let units: Vec<u16> = key[8..].chunks_exact(2).map(|c| u16::from_le_bytes([c[0], c[1]])).take_while(|c| *c != 0).collect();
        Call {
            uid: u32::from_ne_bytes(key[..4].try_into().unwrap()),
            code: u32::from_ne_bytes(key[4..8].try_into().unwrap()),
            interface: String::from_utf16_lossy(&units),
            count,
        }
    }

    pub fn to_json(&self) -> String {
        format!("{{\"kind\":\"binder\",\"uid\":{},\"interface\":{},\"code\":{},\"count\":{}}}", self.uid, quote(&self.interface), self.code, self.count)
    }
}

pub fn name(kind: u32) -> &'static str {
    ["?", "open", "delete", "delete_folder", "create_folder", "rename", "permissions", "connect", "send", "listen", "change_user", "run", "new_process", "exit"]
        .get(kind as usize)
        .unwrap_or(&"?")
}

/// JSON text. Paths come from the apps, so any character may appear.
pub fn quote(t: &str) -> String {
    let mut s = String::with_capacity(t.len() + 2);
    s.push('"');
    for c in t.chars() {
        match c {
            '"' => s.push_str("\\\""),
            '\\' => s.push_str("\\\\"),
            c if (c as u32) < 0x20 || c == '\u{7f}' || c == '\u{2028}' || c == '\u{2029}' => {
                let _ = write!(s, "\\u{:04x}", c as u32);
            }
            c => s.push(c),
        }
    }
    s.push('"');
    s
}

#[cfg(test)]
mod tests {
    use super::*;

    fn event(kind: u32, a: u64, texts: [&[u8]; 2]) -> Event {
        let mut b = vec![0u8; 568];
        b[8..12].copy_from_slice(&7u32.to_ne_bytes());
        b[16..20].copy_from_slice(&10123u32.to_ne_bytes());
        b[20..24].copy_from_slice(&kind.to_ne_bytes());
        b[24..32].copy_from_slice(&a.to_ne_bytes());
        b[40..43].copy_from_slice(b"app");
        b[56..56 + texts[0].len()].copy_from_slice(texts[0]);
        b[312..312 + texts[1].len()].copy_from_slice(texts[1]);
        Event::parse(&b).unwrap()
    }

    #[test]
    fn a_hostile_name_stays_one_json_text() {
        let e = event(OPEN, (libc::O_WRONLY | libc::O_CREAT) as u64, [b"/a\"},\n{\"x", b""]);
        assert!(e.to_json().ends_with(",\"path\":\"/a\\\"},\\u000a{\\\"x\",\"mode\":\"write\",\"create\":true}"), "{}", e.to_json());
    }

    #[test]
    fn addresses() {
        assert_eq!(event(CONNECT, 16, [&[2, 0, 1, 187, 1, 2, 3, 4], b""]).address(), Some(("ipv4", "1.2.3.4".into(), 443)));
        assert_eq!(event(CONNECT, 10, [b"\x01\0\0logdw_zzz", b""]).address(), Some(("unix", "@logdw_z".into(), 0)));
        let mut six = vec![10, 0, 0, 53, 0, 0, 0, 0];
        six.extend([0; 15]);
        six.push(1);
        assert_eq!(event(CONNECT, 28, [&six, b""]).address(), Some(("ipv6", "::1".into(), 53)));
        assert_eq!(event(CONNECT, 0, [&[1, 0], b""]).address(), Some(("unix", "".into(), 0)));
    }

    #[test]
    fn only_a_rename_has_two_paths() {
        assert_eq!(event(RENAME, 0, [b"/a", b"/b"]).text2, "/b");
        assert_eq!(event(OPEN, 0, [b"/a", b"left over"]).text2, "");
        assert!(Event::parse(&[0; 100]).is_none());
    }

    #[test]
    fn binder_names() {
        let mut k = [0u8; 136];
        k[4] = 3;
        for (i, c) in "a.IB".encode_utf16().enumerate() {
            k[8 + i * 2..10 + i * 2].copy_from_slice(&c.to_le_bytes());
        }
        assert_eq!(Call::parse(&k, 9).to_json(), "{\"kind\":\"binder\",\"uid\":0,\"interface\":\"a.IB\",\"code\":3,\"count\":9}");
    }
}
