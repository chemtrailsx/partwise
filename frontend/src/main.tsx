import React from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import "./index.css";
import { setPresenter, setRegion } from "./ui";
import Layout from "./components/Layout";
import ROList from "./pages/ROList";
import RODetail from "./pages/RODetail";
import NewRO from "./pages/NewRO";
import Customer from "./pages/Customer";
import Dashboard from "./pages/Dashboard";
import Network from "./pages/Network";
import Rules from "./pages/Rules";
import Audit from "./pages/Audit";
import Book from "./pages/Book";
import Grade from "./pages/Grade";
import Marketplace from "./pages/Marketplace";
import Report from "./pages/Report";
import Login from "./pages/Login";
import Survey from "./pages/Survey";
import How from "./pages/How";
import Roi from "./pages/Roi";
import Bay from "./pages/Bay";
import Warranty from "./pages/Warranty";
import OemPortal from "./pages/Oem";

// Load the region (currency, units, languages) before the first render.
fetch("/api/meta").then((r) => r.json()).then((m) => { setRegion(m.region); setPresenter(m.presenter); }).catch(() => {}).finally(() =>
ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/c/:token" element={<Customer />} />
        <Route path="/book" element={<Book />} />
        <Route path="/login" element={<Login />} />
        <Route path="/survey" element={<Survey />} />
        <Route element={<Layout />}>
          <Route path="/" element={<Navigate to="/ros" replace />} />
          <Route path="/ros" element={<ROList />} />
          <Route path="/ros/new" element={<NewRO />} />
          <Route path="/ros/:id" element={<RODetail />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/network" element={<Network />} />
          <Route path="/grade" element={<Grade />} />
          <Route path="/marketplace" element={<Marketplace />} />
          <Route path="/report" element={<Report />} />
          <Route path="/how" element={<How />} />
          <Route path="/roi" element={<Roi />} />
          <Route path="/bay" element={<Bay />} />
          <Route path="/warranty" element={<Warranty />} />
          <Route path="/oem" element={<OemPortal />} />
          <Route path="/rules" element={<Rules />} />
          <Route path="/audit" element={<Audit />} />
          <Route path="*" element={<Navigate to="/ros" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </React.StrictMode>,
));
