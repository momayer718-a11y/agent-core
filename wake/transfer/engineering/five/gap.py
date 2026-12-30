"""Second policy. The only change is which balance receives the waiting cost."""

from meter import Meter


class Gap(Meter):
    def bin_for(self,arrival):
        return 0 if self.last is None else arrival-self.last


if __name__=="__main__":
    import accounting
    from runbook import records, save
    data = records(Gap,"two_dev",3)
    data.update(accounting.records("two_dev",data))
    save(data)
