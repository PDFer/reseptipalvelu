import unittest
from datetime import date, timedelta
from unittest.mock import Mock, patch

import reseptipalvelu


class GrocyClientTests(unittest.TestCase):
    def test_missing_api_key_fails_before_request(self):
        with patch.object(reseptipalvelu, "GROCY_API_KEY", None):
            with patch.object(reseptipalvelu.requests, "get") as get:
                with self.assertRaisesRegex(RuntimeError, "GROCY_API_KEY"):
                    reseptipalvelu.grocy_get("objects/recipes")

        get.assert_not_called()

    def test_request_uses_tls_verification_and_timeout(self):
        response = Mock()
        response.json.return_value = {"ok": True}

        with patch.object(reseptipalvelu, "GROCY_API_KEY", "test-key"):
            with patch.object(reseptipalvelu, "GROCY_URL", "https://grocy.example"):
                with patch.object(reseptipalvelu, "GROCY_CA_BUNDLE", "/etc/ssl/grocy.pem"):
                    with patch.object(
                        reseptipalvelu.requests,
                        "get",
                        return_value=response
                    ) as get:
                        result = reseptipalvelu.grocy_get("objects/recipes")

        self.assertEqual(result, {"ok": True})
        get.assert_called_once_with(
            "https://grocy.example/api/objects/recipes",
            headers={"GROCY-API-KEY": "test-key"},
            verify="/etc/ssl/grocy.pem",
            timeout=(3.05, 15)
        )


class MealSelectionTests(unittest.TestCase):
    def test_ignores_non_recipe_entries_and_reuses_shared_data(self):
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        meal_plan = [
            {
                "day": tomorrow,
                "section_id": 1,
                "type": "product",
            },
            {
                "day": tomorrow,
                "section_id": 2,
                "type": "recipe",
                "recipe_id": 42,
                "recipe_servings": 4,
            },
        ]
        sections = [
            {"id": 1, "name": "Aamupala", "time_info": "08:00"},
            {"id": 2, "name": "Lounas", "time_info": "12:00"},
        ]

        def grocy_response(endpoint):
            if endpoint == "objects/meal_plan":
                return meal_plan
            if endpoint == "objects/meal_plan_sections":
                return sections
            if endpoint == "objects/recipes_pos_resolved":
                return [{"product_name": "jauho"}]
            if endpoint == "objects/quantity_units":
                return [{"id": 1, "name": "g"}]
            self.fail(f"Unexpected Grocy endpoint: {endpoint}")

        recipe = {
            "id": 42,
            "name": "Pannukakku",
            "ingredients": [{"product": "jauho"}],
        }

        with patch.object(reseptipalvelu, "grocy_get", side_effect=grocy_response) as get:
            with patch.object(reseptipalvelu, "get_recipe", return_value=recipe) as get_recipe:
                result = reseptipalvelu.get_next_meal()

        self.assertEqual(result["section"]["name"], "Lounas")
        self.assertEqual([item["id"] for item in result["recipes"]], [42])
        get_recipe.assert_called_once_with(
            42,
            servings=4,
            all_ingredients=[{"product_name": "jauho"}],
            quantity_units=[{"id": 1, "name": "g"}]
        )
        self.assertEqual(
            [call.args[0] for call in get.call_args_list].count(
                "objects/recipes_pos_resolved"
            ),
            1
        )
        self.assertEqual(
            [call.args[0] for call in get.call_args_list].count(
                "objects/quantity_units"
            ),
            1
        )


class RouteTests(unittest.TestCase):
    def test_next_meal_route_is_registered_once(self):
        next_routes = [
            rule for rule in reseptipalvelu.app.url_map.iter_rules()
            if rule.rule == "/next" and "GET" in rule.methods
        ]

        self.assertEqual(len(next_routes), 1)

    def test_cook_url_redirects_to_canonical_recipe_page(self):
        response = reseptipalvelu.app.test_client().get(
            "/recipe/42/cook",
            follow_redirects=False
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.headers["Location"], "/recipe/42")

    def test_recipe_page_renders_missing_amount_and_labeled_ingredients(self):
        recipe = {
            "id": 42,
            "name": "Pannukakku",
            "servings": 2,
            "ingredients": [{
                "product": "jauho",
                "display_amount": "2 g",
                "unit": "g",
                "missing": 1,
            }],
            "steps": ["Sekoita"],
            "notes": [],
        }

        with patch.object(reseptipalvelu, "get_recipe", return_value=recipe):
            response = reseptipalvelu.app.test_client().get("/recipe/42")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"<label", response.data)
        self.assertIn(b"Puuttuu 1 g", response.data)

    def test_recipe_api_does_not_expose_internal_errors(self):
        with patch.object(
            reseptipalvelu,
            "get_recipe",
            side_effect=RuntimeError("private upstream detail")
        ):
            response = reseptipalvelu.app.test_client().get("/api/recipe/42")

        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.json, {"error": "Unable to load recipe"})

    def test_next_meal_page_uses_keyboard_accessible_recipe_toggle(self):
        meal = {
            "day": "2026-12-09",
            "section": {"name": "Lounas", "time": "12:00"},
            "recipes": [{
                "id": 42,
                "name": "Pannukakku",
                "servings": 2,
                "ingredients": [],
            }],
        }

        with patch.object(reseptipalvelu, "get_next_meal", return_value=meal):
            response = reseptipalvelu.app.test_client().get("/next")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<button', response.data)
        self.assertIn(b'aria-expanded="false"', response.data)


if __name__ == "__main__":
    unittest.main()
