import React, { useState } from "react";
import { Radar } from "react-chartjs-2";
import {
  Chart as ChartJS,
  RadialLinearScale,
  PointElement,
  LineElement,
  Filler,
  Tooltip,
  Legend,
} from "chart.js";

ChartJS.register(RadialLinearScale, PointElement, LineElement, Filler, Tooltip, Legend);

const BACKEND_URL = "https://okas2000-nasal-ai-backend.hf.space/api/predict";

function App() {
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [overlay, setOverlay] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleFileChange = (e) => setFile(e.target.files[0]);

  const handleSubmit = async () => {
    if (!file) return alert("이미지를 선택하세요.");
    setLoading(true);
    const formData = new FormData();
    formData.append("file", file);

    try {
      const response = await fetch(BACKEND_URL, { method: "POST", body: formData });
      const data = await response.json();
      setResult(data);
      setOverlay(`data:image/png;base64,${data.overlay_mask_png_b64}`);
    } catch (err) {
      alert("분석 중 오류가 발생했습니다.");
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const radarData = result
    ? {
        labels: ["Redness", "Gloss", "Narrowness"],
        datasets: [
          {
            label: "Feature Index (0~1)",
            data: [result.redness_index, result.gloss_ratio, result.narrowness],
            backgroundColor: "rgba(54, 162, 235, 0.2)",
            borderColor: "rgba(54, 162, 235, 1)",
            borderWidth: 2,
          },
        ],
      }
    : null;

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col items-center p-8">
      <h1 className="text-3xl font-bold mb-6 text-blue-700">비강 AI 분석 시스템 v2</h1>

      <div className="bg-white shadow-md rounded-xl p-6 w-full max-w-lg mb-6">
        <h2 className="text-xl font-semibold mb-4">비강 이미지 업로드</h2>
        <input type="file" accept="image/*" onChange={handleFileChange} className="mb-4" />
        <button
          onClick={handleSubmit}
          className="bg-blue-600 text-white px-4 py-2 rounded hover:bg-blue-700"
          disabled={loading}
        >
          {loading ? "분석 중..." : "AI 분석 시작"}
        </button>
      </div>

      {result && (
        <div className="flex flex-col items-center w-full max-w-4xl bg-white shadow-lg rounded-xl p-6">
          <h2 className="text-2xl font-bold text-gray-700 mb-4">AI 분석 결과</h2>

          <div className="flex flex-col md:flex-row gap-6 justify-center">
            <div className="w-full md:w-1/2">
              {overlay && (
                <img src={overlay} alt="AI Overlay" className="w-full rounded-xl border border-gray-200" />
              )}
            </div>
            <div className="w-full md:w-1/2">
              <Radar data={radarData} options={{ scales: { r: { min: 0, max: 1 } } }} />
            </div>
          </div>

          <div className="mt-6 w-full md:w-2/3 text-center">
            <p className="text-lg font-semibold">
              진단: <span className="text-blue-600">{result.diagnosis}</span>
            </p>
            <p>확신도: {(result.confidence * 100).toFixed(1)}%</p>
            <p>비후 등급: {result.hypertrophy_grade}</p>
            <p>협착도: {(result.narrowness * 100).toFixed(1)}%</p>
          </div>

          <div className="mt-8 bg-gray-100 rounded-lg p-4 w-full">
            <h3 className="font-semibold text-gray-700 mb-2">세부 지표</h3>
            <div className="grid grid-cols-2 gap-2 text-sm text-gray-700">
              <p>홍조지수: {(result.redness_index * 100).toFixed(1)}%</p>
              <p>광택비율: {(result.gloss_ratio * 100).toFixed(1)}%</p>
              <p>밝기: {(result.brightness * 100).toFixed(1)}%</p>
              <p>엔트로피: {(result.entropy * 100).toFixed(1)}%</p>
              <p>에지밀도: {(result.edge_density * 100).toFixed(1)}%</p>
            </div>
          </div>

          <pre className="mt-6 text-xs bg-gray-50 p-3 rounded w-full overflow-x-auto">
            {JSON.stringify(result, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}

export default App;
