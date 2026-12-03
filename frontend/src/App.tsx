import { CitationsRoiPane } from './components/CitationsRoiPane';
import { FloorMutationsPane } from './components/FloorMutationsPane';
import { TopTelemetryBar } from './components/TopTelemetryBar';
import { VoiceTranscriptPane } from './components/VoiceTranscriptPane';
import { useYantraVani } from './hooks/useYantraVani';

function App() {
  const {
    connectionState,
    micActive,
    errorMessage,
    isResetting,
    resetError,
    provider,
    floorState,
    firstAudioMs,
    lastToolTiming,
    noiseLevel,
    setNoiseLevel,
    bargeInFlash,
    waveform,
    sessionSeconds,
    bubbles,
    citations,
    citationQuery,
    expandedTerms,
    liveMutations,
    startSession,
    stopSession,
    sendTextTurn,
    resetDemo,
  } = useYantraVani();

  return (
    <div className="flex min-h-screen flex-col bg-[#06090F] text-slate-100 lg:h-screen lg:overflow-hidden">
      <TopTelemetryBar
        connectionState={connectionState}
        provider={provider}
        firstAudioMs={firstAudioMs}
        lastToolTiming={lastToolTiming}
        noiseLevel={noiseLevel}
        onNoiseLevelChange={setNoiseLevel}
        onResetDemo={resetDemo}
        isResetting={isResetting}
        resetError={resetError}
      />

      <main className="grid min-h-0 flex-1 grid-cols-1 gap-3.5 p-3.5 lg:grid-cols-12">
        <div className="flex min-h-0 flex-col lg:col-span-4">
          <VoiceTranscriptPane
            connectionState={connectionState}
            micActive={micActive}
            errorMessage={errorMessage}
            bargeInFlash={bargeInFlash}
            waveform={waveform}
            bubbles={bubbles}
            onStart={startSession}
            onStop={stopSession}
            onSendText={sendTextTurn}
          />
        </div>

        <div className="flex min-h-0 flex-col lg:col-span-4">
          <FloorMutationsPane floorState={floorState} liveMutations={liveMutations} />
        </div>

        <div className="flex min-h-0 flex-col lg:col-span-4">
          <CitationsRoiPane
            citations={citations}
            citationQuery={citationQuery}
            expandedTerms={expandedTerms}
            sessionSeconds={sessionSeconds}
            floorState={floorState}
          />
        </div>
      </main>
    </div>
  );
}

export default App;
