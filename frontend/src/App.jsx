import { Suspense, lazy } from "react";
import { Center, Loader } from "@mantine/core";
import { Navigate, Route, Routes } from "react-router-dom";

import { AppFrame } from "./components/AppFrame";

const DevicePage = lazy(() => import("./pages/DevicePage"));
const LockinPage = lazy(() => import("./pages/LockinPage"));
const MicrowavePage = lazy(() => import("./pages/MicrowavePage"));
const LaserPage = lazy(() => import("./pages/LaserPage"));
const OdmrPage = lazy(() => import("./pages/OdmrPage"));
const CurrentPage = lazy(() => import("./pages/CurrentPage"));
const StateEstimationPage = lazy(() => import("./pages/StateEstimationPage"));
const AccuracyPage = lazy(() => import("./pages/AccuracyPage"));

export default function App() {
  return (
    <AppFrame>
      <Suspense
        fallback={
          <Center mih="60vh">
            <Loader color="cyan" />
          </Center>
        }
      >
        <Routes>
          <Route path="/" element={<Navigate to="/device" replace />} />
          <Route path="/device" element={<DevicePage />} />
          <Route path="/lockin" element={<LockinPage />} />
          <Route path="/microwave" element={<MicrowavePage />} />
          <Route path="/laser" element={<LaserPage />} />
          <Route path="/odmr" element={<OdmrPage />} />
          <Route path="/current" element={<CurrentPage />} />
          <Route path="/state-estimation" element={<StateEstimationPage />} />
          <Route path="/accuracy" element={<AccuracyPage />} />
        </Routes>
      </Suspense>
    </AppFrame>
  );
}
