import unittest
from unittest.mock import Mock, patch

import launch_ai as app


class LauncherTest(unittest.TestCase):
    def test_render_target(self):
        url = "https://demo-one.trycloudflare.com"
        with patch.object(app, "request", side_effect=[
            b'{"serviceDetails":{"url":"https://breastcare-backend-v3.onrender.com"}}',
            b'{}', b'{}'
        ]) as api:
            app.publish({"RENDER_SERVICE_ID":"srv-demo", "RENDER_API_KEY":"test"}, url)
            self.assertEqual(api.call_count, 3)
            update, deploy = api.call_args_list[1:]
            self.assertTrue(update.args[0].endswith("/srv-demo/env-vars/OLLAMA_BASE_URL"))
            self.assertEqual(update.args[1], "PUT")
            self.assertEqual(update.args[3], {"value": url})
            self.assertEqual(deploy.args[3], {"deployMode": "deploy_only"})

    def test_wrong_destination(self):
        with patch.object(app, "render", return_value=b'{}') as api:
            with self.assertRaises(ValueError):
                app.publish({}, "https://wrong.invalid")
            api.assert_not_called()
            with self.assertRaises(ValueError):
                app.publish({}, "https://demo.trycloudflare.com")
            self.assertEqual(api.call_count, 1)

    def test_restart_preserves_deploy_until_url_changes(self):
        first, second = Mock(), Mock()
        first.poll.side_effect = [None, 1]
        with patch.object(app, "ensure_ollama"), patch.object(app, "ensure", return_value={app.MODEL}), \
             patch.object(app, "dotenv_values", return_value={"AGENT_TUNNEL_KEY":"x"*40}), \
             patch.object(app, "start_tunnel", side_effect=[(first,"url1"),(second,"url2")]), \
             patch.object(app, "request", return_value=b'{"models":[{"name":"breastcare-vn-instruct:latest"}]}'), \
             patch.object(app, "publish") as publish, patch.object(app,"check_status",return_value=359), \
             patch.object(app.time,"monotonic",side_effect=[1,1,1,1,25,210,210,210,210]), \
             patch.object(app.time,"sleep",side_effect=[None,None,KeyboardInterrupt]), \
             patch.object(app.webbrowser,"open") as browser:
            with self.assertRaises(KeyboardInterrupt):
                app.monitor({"enabled":True}, [])
            self.assertEqual([c.args[1] for c in publish.call_args_list], ["url1","url2"])
            browser.assert_called_once_with(app.SITE)

    def test_dns_timeout_keeps_registered_url(self):
        tunnel = Mock()
        tunnel.poll.return_value = None
        error = app.URLError(app.socket.gaierror(11001, "getaddrinfo failed"))
        with patch.object(app, "ensure_ollama"), patch.object(app, "ensure", return_value={app.MODEL}), \
             patch.object(app, "dotenv_values", return_value={"AGENT_TUNNEL_KEY":"x"*40}), \
             patch.object(app, "start_tunnel", return_value=(tunnel,"https://demo.trycloudflare.com")) as start, \
             patch.object(app, "request", side_effect=error), patch.object(app, "publish") as publish, \
             patch.object(app, "check_status", side_effect=[RuntimeError("starting")]*5+[359]), \
             patch.object(app.time, "sleep", side_effect=[None]*5+[KeyboardInterrupt]), \
             patch.object(app.webbrowser, "open") as browser:
            with self.assertRaises(KeyboardInterrupt):
                app.monitor({"enabled":True}, [])
            start.assert_called_once()
            publish.assert_called_once()
            tunnel.terminate.assert_not_called()
            browser.assert_called_once_with(app.SITE)

    def test_rejected_key_is_not_dns(self):
        with app.HTTPError("mock",403,"Forbidden",{},None) as error, patch.object(app,"request",side_effect=error):
            with self.assertRaises(app.HTTPError):
                app.check_tunnel("https://demo.trycloudflare.com", "test")

    def test_wait_for_registration(self):
        proc = Mock()
        proc.stdout = ["| https://demo.trycloudflare.com |", "INF Registered tunnel connection connIndex=0"]
        with patch.object(app.subprocess, "Popen", return_value=proc):
            self.assertEqual(app.start_tunnel([]), (proc, "https://demo.trycloudflare.com"))
            proc.stdout = ["| https://demo.trycloudflare.com |"]
            with self.assertRaises(RuntimeError):
                app.start_tunnel([])

    def test_local_only(self):
        with patch.object(app, "ensure_ollama"), patch.object(app, "local"), \
             patch.object(app,"check_status",return_value=359), patch.object(app,"publish") as publish, \
             patch.object(app.time,"sleep",side_effect=KeyboardInterrupt), patch.object(app.webbrowser,"open") as browser:
            with self.assertRaises(KeyboardInterrupt):
                app.monitor(None, [])
            publish.assert_not_called()
            browser.assert_called_once_with(app.UI)
