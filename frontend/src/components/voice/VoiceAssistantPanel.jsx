import React, { useState, useRef, useEffect } from 'react';
import toast from 'react-hot-toast';
import { Mic, Square, Volume2, VolumeX, AlertCircle, Loader2 } from 'lucide-react';
import { aiService } from '../../services/marketplaceService';
import { useLanguage } from '../../context/LanguageContext';

export default function VoiceAssistantPanel({
  conversationId,
  onConversationUpdate,
}) {
  const { t } = useLanguage();

  const [statusInfo, setStatusInfo] = useState(null);
  const [recording, setRecording] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [turns, setTurns] = useState([]);
  const [errorMsg, setErrorMsg] = useState('');
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [micLevel, setMicLevel] = useState(0);

  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const audioRef = useRef(null);
  const audioContextRef = useRef(null);
  const monitorFrameRef = useRef(null);
  const recordingStartedAtRef = useRef(0);

  useEffect(() => {
    aiService
      .voiceStatus()
      .then(setStatusInfo)
      .catch(() => setStatusInfo({ elevenlabs_configured: false }));
  }, []);

  useEffect(() => {
    if (!recording) return undefined;
    const timer = window.setInterval(() => {
      setRecordingSeconds(Math.floor((Date.now() - recordingStartedAtRef.current) / 1000));
    }, 250);
    return () => window.clearInterval(timer);
  }, [recording]);

  useEffect(() => () => {
    if (monitorFrameRef.current != null) cancelAnimationFrame(monitorFrameRef.current);
    if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
      audioContextRef.current.close();
    }
  }, []);

  const monitorMicrophone = (stream) => {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextClass) return;
    try {
      const context = new AudioContextClass();
      const analyser = context.createAnalyser();
      analyser.fftSize = 1024;
      context.resume().catch(() => {});
      context.createMediaStreamSource(stream).connect(analyser);
      audioContextRef.current = context;
      const samples = new Uint8Array(analyser.fftSize);
      let lastUpdate = 0;
      const sampleLevel = (timestamp) => {
        if (timestamp - lastUpdate >= 100) {
          analyser.getByteTimeDomainData(samples);
          let sumSquares = 0;
          for (const sample of samples) {
            const normalized = (sample - 128) / 128;
            sumSquares += normalized * normalized;
          }
          const rms = Math.sqrt(sumSquares / samples.length);
          setMicLevel(Math.min(100, Math.round(rms * 600)));
          lastUpdate = timestamp;
        }
        monitorFrameRef.current = requestAnimationFrame(sampleLevel);
      };
      monitorFrameRef.current = requestAnimationFrame(sampleLevel);
    } catch {
      // Recording can continue if the browser does not support the level meter.
    }
  };

  const stopMicrophoneMonitor = () => {
    if (monitorFrameRef.current != null) cancelAnimationFrame(monitorFrameRef.current);
    monitorFrameRef.current = null;
    if (audioContextRef.current && audioContextRef.current.state !== 'closed') {
      audioContextRef.current.close();
    }
    audioContextRef.current = null;
    setMicLevel(0);
  };

  const stopPlayback = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      setSpeaking(false);
    }
  };

  const startRecording = async () => {
    setErrorMsg('');
    stopPlayback(); // allow interrupting assistant speech
    if (!navigator.mediaDevices?.getUserMedia) {
      setErrorMsg('Microphone capture is not supported in this browser.');
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          autoGainControl: true,
          echoCancellation: true,
          noiseSuppression: true,
        },
      });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      setRecordingSeconds(0);
      recordingStartedAtRef.current = Date.now();
      monitorMicrophone(stream);

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop());
        setRecordingSeconds(Math.ceil((Date.now() - recordingStartedAtRef.current) / 1000));
        stopMicrophoneMonitor();
        const blob = new Blob(chunksRef.current, {
          type: recorder.mimeType || chunksRef.current[0]?.type || 'audio/webm',
        });
        if (blob.size < 1000) {
          setErrorMsg(`Only ${blob.size} bytes were captured. The microphone may be silent or the recording too short. Check the input level and try again.`);
          return;
        }
        await sendVoiceTurn(blob);
      };

      mediaRecorderRef.current = recorder;
      recorder.start(1000); // Capture audio in short chunks, then transcribe the combined recording.
      setRecording(true);
    } catch {
      setErrorMsg('Microphone permission denied or no microphone detected.');
      toast.error('Please allow microphone access.');
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && recording) {
      mediaRecorderRef.current.stop();
      setRecording(false);
    }
  };

  const sendVoiceTurn = async (audioBlob) => {
    setProcessing(true);
    setErrorMsg('');
    try {
      const res = await aiService.voiceConverse(audioBlob, conversationId);
      setTurns((prev) => [
        ...prev,
        { role: 'user', text: res.user_text },
        { role: 'assistant', text: res.assistant_text },
      ]);
      onConversationUpdate?.(res.conversation_id);

      if (res.audio_base64) {
        const audio = new Audio(`data:${res.audio_mime_type};base64,${res.audio_base64}`);
        audioRef.current = audio;
        audio.onplay = () => setSpeaking(true);
        audio.onended = () => setSpeaking(false);
        audio.onerror = () => setSpeaking(false);
        audio.play().catch(() => setSpeaking(false));
      } else if (res.tts_error) {
        toast.error(`Voice playback note: ${res.tts_error}`);
      }
    } catch (err) {
      const msg =
        err.response?.data?.detail || 'Voice conversation request failed.';
      setErrorMsg(msg);
      toast.error(msg);
    } finally {
      setProcessing(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Status Banner */}
      <div className="flex flex-wrap items-center justify-between gap-3 p-4 rounded-xl bg-agri-50 dark:bg-slate-800 border border-agri-200 dark:border-slate-700">
        <div className="text-xs space-y-0.5">
          <div className="font-bold text-slate-900 dark:text-white">
            Voice Chat (ElevenLabs Scribe to External Chat API to ElevenLabs TTS)
          </div>
          <div className="text-slate-500">
            Services: ElevenLabs Scribe ({statusInfo?.stt_model || 'loading'}) {statusInfo?.elevenlabs_configured ? 'ready' : 'not configured'}
            {' | '}voice {statusInfo?.voice_id_configured ? 'ready' : 'not configured'}
            {' | '}chat API {statusInfo?.external_chat_configured ? 'ready' : 'not configured'}
          </div>
        </div>

      </div>

      {errorMsg && (
        <div className="p-3.5 rounded-xl bg-red-50 dark:bg-red-950/30 border border-red-200 text-red-700 dark:text-red-300 text-xs flex items-start gap-2">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{errorMsg}</span>
        </div>
      )}

      <p className="text-xs text-slate-500">Speech language is auto-detected. The chat service chooses the reply language, and ElevenLabs reads its reply aloud.</p>

      {/* Microphone Control */}
      <div className="flex flex-col items-center justify-center py-6 gap-4 bg-slate-50 dark:bg-slate-800/40 rounded-2xl border border-slate-200 dark:border-slate-800">
        <button
          type="button"
          disabled={processing}
          onClick={recording ? stopRecording : startRecording}
          className={`w-20 h-20 rounded-full flex items-center justify-center text-white shadow-xl transition transform hover:scale-105 ${
            recording
              ? 'bg-red-600 animate-pulse'
              : 'agri-gradient'
          } disabled:opacity-50`}
        >
          {processing ? (
            <Loader2 className="w-8 h-8 animate-spin" />
          ) : recording ? (
            <Square className="w-8 h-8" />
          ) : (
            <Mic className="w-8 h-8" />
          )}
        </button>

        <div className="text-sm font-semibold text-slate-700 dark:text-slate-200">
          {processing
            ? 'Transcribing with ElevenLabs, contacting the chat service, and preparing speech...'
            : recording
            ? `${t('ai.stop_recording')} (Recording...)`
            : t('ai.start_recording')}
        </div>

        {recording && (
          <div className="w-full max-w-sm px-4 text-center space-y-1.5">
            <div className="flex items-center justify-between text-xs text-slate-500">
              <span>Recording: {recordingSeconds}s</span>
              <span>{micLevel < 2 ? 'No mic signal detected' : 'Microphone is picking up sound'}</span>
            </div>
            <div
              role="meter"
              aria-label="Microphone input level"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={micLevel}
              className="h-2 rounded-full bg-slate-200 dark:bg-slate-700 overflow-hidden"
            >
              <div
                className={`h-full transition-[width] duration-100 ${micLevel < 2 ? 'bg-red-500' : 'bg-green-500'}`}
                style={{ width: `${micLevel}%` }}
              />
            </div>
            {micLevel < 2 && <p className="text-[11px] text-amber-700">Check your selected microphone and browser permission.</p>}
          </div>
        )}

        {speaking && (
          <button
            type="button"
            onClick={stopPlayback}
            className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full bg-amber-100 text-amber-900 text-xs font-semibold hover:bg-amber-200"
          >
            <VolumeX className="w-4 h-4" />
            Stop / Interrupt Audio
          </button>
        )}
      </div>

      {/* Transcript Turns */}
      {turns.length > 0 && (
        <div className="space-y-3 max-h-72 overflow-y-auto">
          {turns.map((turn, idx) => (
            <div
              key={idx}
              className={`p-3.5 rounded-xl text-sm ${
                turn.role === 'user'
                  ? 'bg-agri-600 text-white ml-8'
                  : 'bg-slate-100 dark:bg-slate-800 mr-8'
              }`}
            >
              <div className="text-[10px] uppercase opacity-75 mb-1 flex items-center gap-1">
                {turn.role === 'user' ? 'You (Recognized Speech)' : 'AgriConnect Voice AI'}
                {turn.role === 'assistant' && <Volume2 className="w-3 h-3" />}
              </div>
              <p className="whitespace-pre-wrap">{turn.text}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
