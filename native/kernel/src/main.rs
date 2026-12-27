//! om-kernel: what an app does, seen from inside the kernel. Needs root.
//!
//! om-kernel check                          what this phone lets us see, as JSON
//! om-kernel watch --uid N [--uid N]...     events as JSON lines, until --seconds or a closed pipe
mod event;
mod probes;
mod selftest;

use std::io::Write;
use std::os::fd::AsRawFd;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::{Duration, Instant};

fn usage() -> ! {
    eprintln!("om-kernel check\nom-kernel watch --uid N [--uid N]... [--seconds S] [--kinds open,connect,...]");
    std::process::exit(2)
}

static STOP: AtomicBool = AtomicBool::new(false);

extern "C" fn stop(_: i32) {
    STOP.store(true, Ordering::Relaxed);
}

fn main() {
    // A reader that leaves ends the watch: writing then fails instead of killing us in the middle.
    // And being asked to stop ends it with its summary and without leaving probes.
    unsafe {
        libc::signal(libc::SIGPIPE, libc::SIG_IGN);
        for s in [libc::SIGTERM, libc::SIGINT, libc::SIGHUP] {
            libc::signal(s, stop as extern "C" fn(i32) as usize);
        }
    }
    let args: Vec<String> = std::env::args().skip(1).collect();
    let result = match args.first().map(String::as_str) {
        Some("check") => check(),
        Some("watch") => watch(&args[1..]),
        _ => usage(),
    };
    if let Err(e) = result {
        println!("{{\"error\":{}}}", event::quote(&probes::chain(&*e)));
        std::process::exit(1);
    }
}

fn check() -> probes::Result<()> {
    let mut engine = probes::Engine::new()?;
    let seen = engine.start(probes::KINDS)?;
    println!("{}", probes::report(&seen));
    Ok(())
}

fn watch(args: &[String]) -> probes::Result<()> {
    let (mut uids, mut seconds, mut kinds) = (Vec::new(), u64::MAX, probes::KINDS.to_vec());
    let mut it = args.iter();
    while let Some(a) = it.next() {
        let value = it.next().unwrap_or_else(|| usage());
        match a.as_str() {
            "--uid" => uids.push(value.parse::<u32>().unwrap_or_else(|_| usage())),
            "--seconds" => seconds = value.parse().unwrap_or_else(|_| usage()),
            "--kinds" => kinds.retain(|k| value.split(',').any(|v| v == k.name())),
            _ => usage(),
        }
    }
    if uids.is_empty() || uids.len() > 1000 || kinds.is_empty() {
        usage()
    }
    let mut engine = probes::Engine::new()?;
    let seen = engine.start(&kinds)?;
    let mut out = std::io::BufWriter::new(std::io::stdout().lock());
    writeln!(out, "{}", probes::report(&seen))?;
    out.flush()?;
    for uid in &uids {
        engine.follow(*uid)?;
    }
    let began = Instant::now();
    let mut closed = libc::pollfd { fd: std::io::stdout().as_raw_fd(), events: 0, revents: 0 };
    while began.elapsed().as_secs() < seconds && !STOP.load(Ordering::Relaxed) {
        let lost = engine.poll(Duration::from_millis(200), |e| {
            let _ = writeln!(out, "{}", e.to_json());
        })?;
        if lost > 0 {
            writeln!(out, "{{\"kind\":\"lost\",\"count\":{lost}}}")?;
        }
        let gone = unsafe { libc::poll(&mut closed, 1, 0) } > 0 && closed.revents & libc::POLLERR != 0;
        if gone || out.flush().is_err() {
            return Ok(());
        }
    }
    for uid in &uids {
        engine.unfollow(*uid);
    }
    for call in engine.binder()? {
        writeln!(out, "{}", call.to_json())?;
    }
    out.flush()?;
    Ok(())
}
