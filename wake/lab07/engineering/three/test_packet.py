"""Small synthetic mark collisions, separate from transfer trials."""

from unittest import TestCase, main

from packet import Packet


class PacketTests(TestCase):
    def view(self, old, events):
        model = Packet([[i, 0, 1, marks] for i, marks in enumerate(old)])
        state = model.start
        for query, marks in events:
            state = model.observe(state, (query, 0, 1, marks))
        return dict(zip(model.fields + model.names, model.notice(state), strict=True))

    def test_moving_while_the_missing_name_stays(self):
        # Token 1 persists as a background name. Token 2 disappears from
        # the first job, though the next vulnerable job relies on token 1.
        row = self.view([3, 1], [(0, 5)])
        self.assertEqual(row["lost_intersection"], 2)
        self.assertEqual(row["whole_intersection"], 3)
        self.assertEqual(row["reopen"], 0)
        self.assertEqual(row["added"], 0)
        self.assertEqual(row["packet"], 2)

    def test_a_pure_addition_is_a_change(self):
        row = self.view([1, 1], [(0, 3)])
        self.assertEqual(row["lost_intersection"], -1)
        self.assertEqual(row["packet"], 2)

    def test_old_background_is_not_new_evidence(self):
        row = self.view([3, 9, 1], [(0, 4), (1, 9)])
        self.assertEqual(row["reopen"], 0)
        self.assertEqual(row["added"], 4)
        self.assertEqual(row["packet"], 4)

    def test_new_name_eliminates_candidate(self):
        row = self.view([3, 4, 1, 2], [(0, 4), (1, 5)])
        self.assertEqual(row["whole_intersection"], 0)
        self.assertEqual(row["packet"], 0)
        self.assertEqual(row["added"], 8)


if __name__ == "__main__":
    main()
