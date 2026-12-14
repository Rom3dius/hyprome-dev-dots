//! Exercise real-time remote partials without typing into the desktop.
use std::time::{Duration, Instant};
use tokio::sync::mpsc;
use voxtype::config::{Config, WhisperMode};
use voxtype::transcribe::{create_transcriber, StreamingEvent};

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let wav = std::env::args().nth(1).expect("path to 16 kHz mono WAV");
    let mut reader = hound::WavReader::open(wav)?;
    assert_eq!(reader.spec().sample_rate, 16_000);
    assert_eq!(reader.spec().channels, 1);
    let samples = reader
        .samples::<i16>()
        .map(|s| s.map(|s| s as f32 / 32768.0))
        .collect::<Result<Vec<_>, _>>()?;
    let duration = samples.len() as f32 / 16_000.0;
    let mut config = Config::default();
    config.whisper.mode = Some(WhisperMode::Remote);
    config.whisper.remote_endpoint = Some("http://127.0.0.1:1337".into());
    config.whisper.remote_model = Some("whisper-v3:turbo".into());
    config.whisper.remote_timeout_secs = Some(180);
    config.whisper.streaming = true;
    config.streaming = Some(voxtype::config::StreamingConfig {
        interval_secs: 0.8,
        revision_mode: true,
        ..Default::default()
    });
    let transcriber = create_transcriber(&config)?;
    let (tx, rx) = mpsc::channel(256);
    let mut handle = transcriber
        .as_streaming()
        .expect("remote streaming enabled")
        .start_stream(rx)?;
    let start = Instant::now();
    let feeding = tokio::spawn(async move {
        for chunk in samples.chunks(1600) {
            tx.send(chunk.to_vec()).await.unwrap();
            tokio::time::sleep(Duration::from_millis(100)).await;
        }
    });
    let mut text = String::new();
    let mut live_events = 0;
    let mut revisions = 0;
    while let Some(event) =
        tokio::time::timeout(Duration::from_secs(190), handle.events.recv()).await?
    {
        let elapsed = start.elapsed().as_secs_f32();
        match event {
            StreamingEvent::Partial { text: delta, .. }
            | StreamingEvent::Final { text: delta, .. } => {
                if elapsed < duration {
                    live_events += 1;
                }
                text.push_str(&delta);
            }
            StreamingEvent::Replace {
                backspace,
                text: delta,
                ..
            } => {
                if elapsed < duration {
                    live_events += 1;
                }
                revisions += 1;
                let keep = text
                    .chars()
                    .count()
                    .checked_sub(backspace)
                    .expect("revision cannot delete preceding text");
                text = text.chars().take(keep).collect();
                text.push_str(&delta);
            }
            StreamingEvent::Error(error) => anyhow::bail!("stream failed: {error}"),
            StreamingEvent::Ended => break,
        }
        println!("{elapsed:.2}s: {text}");
    }
    feeding.await?;
    handle.task.await??;
    assert!(live_events > 0, "must emit text before recording ends");
    assert!(text.to_lowercase().contains("fellow americans"), "{text}");
    assert!(
        text.to_lowercase().contains("do for your country"),
        "{text}"
    );
    assert_eq!(
        text.to_lowercase().matches("fellow americans").count(),
        (duration / 11.0).round() as usize,
        "repeated or lost speech: {text}"
    );
    println!("PASS: {live_events} live events, {revisions} revisions; final: {text}");
    Ok(())
}
