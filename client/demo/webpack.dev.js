const { merge } = require("webpack-merge");
const common = require("./webpack.common.js");

module.exports = merge(common, {
  mode: "development",
  devtool: "inline-source-map",
  devServer: {
    static: "./dist",
    port: 3000,
    hot: true,
    historyApiFallback: true,
    proxy: [
      {
        context: ["/api", "/info", "/performance", "/update_settings",
          "/upload_file", "/concat_uploaded_file", "/load_model",
          "/onnx", "/merge_model", "/update_model_default",
          "/update_model_info", "/upload_model_assets",
          "/upload_hot_audio", "/hot_audios", "/hot_audio",
          "/play_hot_audio", "/stop_hot_audio", "/hot_audio_playing",
          "/rename_hot_audio", "/update_hotkeys_body",
          "/hotkey_status"],
        target: "http://localhost:18888",
      },
      {
        context: ["/socket.io"],
        target: "http://localhost:18888",
        ws: true,
      },
    ],
  },
});
