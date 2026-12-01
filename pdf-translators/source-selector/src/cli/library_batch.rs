use super::*;
use crate::library_batch::{Batch, scheduler::status};
use std::num::NonZeroUsize;
#[derive(Subcommand)]
pub(super) enum Command {
    /// Recover Markdown from image-only PDF exceptions.
    Ocr {
        #[command(subcommand)]
        command: crate::library_batch::ocr::Command,
    },
    Start {
        #[arg(long)]
        root: PathBuf,
        #[arg(long)]
        state: PathBuf,
        #[arg(long, default_value = "4")]
        workers: NonZeroUsize,
    },
    Resume {
        #[arg(long)]
        state: PathBuf,
        #[arg(long, default_value = "4")]
        workers: NonZeroUsize,
    },
    Status {
        #[arg(long)]
        state: PathBuf,
    },
    RetryFailed {
        #[arg(long)]
        state: PathBuf,
        #[arg(long)]
        path: Option<PathBuf>,
        #[arg(long, default_value = "4")]
        workers: NonZeroUsize,
    },
}
pub(super) fn execute(command: &Command) -> Result<ExitCode> {
    let value = match command {
        Command::Ocr { command } => {
            print_json(&crate::library_batch::ocr::execute(command)?)?;
            return Ok(ExitCode::SUCCESS);
        }
        Command::Status { state } => {
            let db = rusqlite::Connection::open_with_flags(
                state,
                rusqlite::OpenFlags::SQLITE_OPEN_READ_ONLY,
            )?;
            print_json(&status(&db)?)?;
            return Ok(ExitCode::SUCCESS);
        }
        Command::Start {
            root,
            state,
            workers,
        } => Batch::start(root, state)?.run(workers.get())?,
        Command::Resume { state, workers } => Batch::resume(state)?.run(workers.get())?,
        Command::RetryFailed {
            state,
            workers,
            path,
        } => {
            use std::os::unix::ffi::OsStrExt;
            let mut batch = Batch::resume(state)?;
            batch.db.execute("UPDATE docs SET status='ready',attempts=0,error=NULL WHERE status='failed' AND (?1 IS NULL OR path=?1) AND target NOT IN (SELECT target FROM docs GROUP BY target HAVING count(*)>1)",[path.as_ref().map(|p|p.as_os_str().as_bytes())])?;
            batch.run(workers.get())?
        }
    };
    print_json(&value)?;
    Ok(match value["phase"].as_str() {
        Some("complete") => ExitCode::SUCCESS,
        Some("finished_with_exceptions") => ExitCode::FAILURE,
        _ => ExitCode::from(75),
    })
}
