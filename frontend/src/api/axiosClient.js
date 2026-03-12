import axios from "axios";

const axiosClient = axios.create({
  baseURL: "http://localhost:8000",
  headers: {
    "Content-Type": "application/json"
  }
});

export const logInteraction = (data) =>
  axiosClient.post("/interactions/", data).then((response) => response.data);

export const editInteraction = (id, data) =>
  axiosClient.patch(`/interactions/${id}`, data).then((response) => response.data);

export const fetchInteractions = (filter) =>
  axiosClient
    .get("/interactions/", {
      params: filter ? { hcp_name: filter } : {}
    })
    .then((response) => response.data);

export const chatWithAgent = (message, history, interactionId) =>
  axiosClient
    .post("/agent/chat", {
      message,
      history,
      interaction_id: interactionId
    })
    .then((response) => response.data);

export default axiosClient;
