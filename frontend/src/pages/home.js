// pages/Home.js — Dashboard page wrapper
import React from "react";
import Dashboard from "../components/dashboard";

export default function Home({ session, onSessionKilled }) {
  return <Dashboard session={session} onSessionKilled={onSessionKilled} />;
}