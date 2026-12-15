//! Exercise real-time remote partials without typing into the desktop.
use std::time::{Duration, Instant};
use tokio::sync::mpsc;
use voxtype::config::{Config, WhisperMode};
use voxtype::transcribe::{create_transcriber, StreamingEvent};

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let _ = tracing_subscriber::fmt()
        .with_env_filter(std::env::var("RUST_LOG").unwrap_or_else(|_| "warn".into()))
        .with_ansi(false)
        .try_init();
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
        interval_secs: 0.35,
        min_audio_secs: 0.3,
        max_buffer_secs: 16.0,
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
    let (stopped_tx, stopped_rx) = tokio::sync::oneshot::channel();
    let feeding = tokio::spawn(async move {
        for chunk in samples.chunks(1600) {
            tx.send(chunk.to_vec()).await.unwrap();
            tokio::time::sleep(Duration::from_millis(100)).await;
        }
        drop(tx);
        let _ = stopped_tx.send(Instant::now());
    });
    let mut text = String::new();
    let mut live_events = 0;
    let mut revisions = 0;
    let mut first_event = None;
    let mut ended_at = None;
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
            StreamingEvent::Ended => {
                ended_at = Some(Instant::now());
                break;
            }
        }
        first_event.get_or_insert(elapsed);
        println!("{elapsed:.2}s: {text}");
    }
    feeding.await?;
    handle.task.await??;
    let stopped_at = stopped_rx.await?;
    assert!(live_events > 0, "must emit text before recording ends");
    assert!(text.to_lowercase().contains("fellow americans"), "{text}");
    assert!(
        duration < 11.0 || text.to_lowercase().contains("do for your country"),
        "{text}"
    );
    assert_eq!(
        text.to_lowercase().matches("fellow americans").count(),
        (duration / 11.0).floor() as usize + usize::from(duration % 11.0 >= 3.0),
        "repeated or lost speech: {text}"
    );
    println!("PASS: {live_events} live events, {revisions} revisions; final: {text}");
    println!(
        "METRICS: {}",
        serde_json::json!({
            "audio_secs": duration, "first_text_secs": first_event,
            "stop_to_final_secs": ended_at.expect("Ended event").duration_since(stopped_at).as_secs_f32(),
            "capture_elapsed_secs": stopped_at.duration_since(start).as_secs_f32(),
            "live_events": live_events, "revisions": revisions,
            "repetitions": text.to_lowercase().matches("fellow americans").count(),
        })
    );
    Ok(())
}
