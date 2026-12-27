//! A probe that attaches may still see nothing (the compiler copied its function into its callers),
//! or read the wrong argument (it changed between kernels). So each one watches a child of ours do
//! the action once, and only counts if it tells exactly what the child did.
use crate::event::{self, Event};
use std::ffi::CString;

/// Nobody has it, and nothing of it is left behind: every path here is one that does not exist.
pub const UID: u32 = 98765;
const AT: &str = "/om-kernel-check";
const PORT: u16 = 9;

fn c(s: &str) -> CString {
    CString::new(s).unwrap()
}

/// The action of `kind`, in a child with [UID]. Whether it works does not matter, only that it is seen.
pub fn act(kind: u32) -> i32 {
    let (path, to) = (c(AT), c("/om-kernel-check-2"));
    let service = [c("/system/bin/service"), c("check"), c("activity")];
    let argv = [service[0].as_ptr(), service[1].as_ptr(), service[2].as_ptr(), std::ptr::null()];
    let shell = [c("/system/bin/true")];
    let true_argv = [shell[0].as_ptr(), std::ptr::null()];
    unsafe {
        let child = libc::fork();
        if child != 0 {
            if child > 0 {
                libc::waitpid(child, std::ptr::null_mut(), 0);
            }
            return child;
        }
        let quiet = libc::open(c"/dev/null".as_ptr(), libc::O_RDWR);
        libc::dup2(quiet, 1);
        libc::dup2(quiet, 2);
        if libc::setgid(UID) != 0 || libc::setuid(UID) != 0 {
            libc::_exit(1);
        }
        let mut a: libc::sockaddr_in = std::mem::zeroed();
        a.sin_family = libc::AF_INET as _;
        a.sin_port = PORT.to_be();
        a.sin_addr.s_addr = u32::from_ne_bytes([127, 0, 0, 1]);
        let (address, len) = (&a as *const _ as *const libc::sockaddr, std::mem::size_of_val(&a) as u32);
        let socket = |kind: i32| libc::socket(libc::AF_INET, kind | libc::SOCK_NONBLOCK, 0);
        match kind {
            event::OPEN => drop(libc::open(path.as_ptr(), libc::O_RDWR)),
            event::UNLINK => drop(libc::unlink(path.as_ptr())),
            event::RMDIR => drop(libc::rmdir(path.as_ptr())),
            event::MKDIR => drop(libc::mkdir(path.as_ptr(), 0o711)),
            event::RENAME => drop(libc::rename(path.as_ptr(), to.as_ptr())),
            event::CHMOD => drop(libc::chmod(path.as_ptr(), 0o711)),
            event::CONNECT => drop(libc::connect(socket(libc::SOCK_STREAM), address, len)),
            event::SENDTO => drop(libc::sendto(socket(libc::SOCK_DGRAM), path.as_ptr() as _, 1, 0, address, len)),
            event::BIND => drop(libc::bind(socket(libc::SOCK_STREAM), address, len)),
            // Refused, so nothing changes; the change that is seen is the one above, from root.
            event::CRED => {}
            event::EXEC => drop(libc::execv(true_argv[0], true_argv.as_ptr())),
            event::FORK => {
                let grandchild = libc::fork();
                if grandchild > 0 {
                    libc::waitpid(grandchild, std::ptr::null_mut(), 0);
                }
            }
            super::probes::BINDER => drop(libc::execv(argv[0], argv.as_ptr())),
            _ => {}
        }
        libc::_exit(0)
    }
}

/// If `e` tells what [act] did.
pub fn matches(kind: u32, child: i32, e: &Event) -> bool {
    if e.kind != kind || e.pid != child as u32 {
        return false;
    }
    match kind {
        event::OPEN => e.path() == AT && e.a & 3 == libc::O_RDWR as u64,
        event::UNLINK | event::RMDIR => e.path() == AT,
        event::MKDIR | event::CHMOD => e.path() == AT && e.a & 0o777 == 0o711,
        event::RENAME => e.path() == AT && e.text2 == "/om-kernel-check-2",
        event::CONNECT | event::SENDTO | event::BIND => e.address() == Some(("ipv4", "127.0.0.1".into(), PORT)),
        event::CRED => e.a == UID as u64 && e.b == UID as u64,
        event::EXEC => e.path() == "/system/bin/true",
        event::FORK => e.a > 0 && e.a != child as u64,
        event::EXIT => true,
        _ => false,
    }
}
