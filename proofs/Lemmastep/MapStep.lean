namespace Lemmastep.MapStep

def Assoc (α β : Type) := List (α × β)

def keys {α β : Type} : Assoc α β → List α
  | [] => []
  | (k, _) :: rest => k :: keys rest

def lookup {α β : Type} [BEq α] (k : α) : Assoc α β → Option β
  | [] => none
  | (k', v) :: rest => if k == k' then some v else lookup k rest

theorem lookup_nil {α β : Type} [BEq α] (k : α) :
    lookup (β := β) k ([] : Assoc α β) = none := rfl

/-- 辅证匣可核条目（同票轴唯一走「辅证匣」）：相等判定自反。
    对合法 BEq（LawfulBEq）键类型，`(k == k) = true`；
    插入命中主票的 if 真支只认这张辅证票，不另嵌反射轴。 -/
theorem beq_refl_gap {α : Type} [BEq α] [LawfulBEq α] (k : α) :
    (k == k) = true :=
  LawfulBEq.rfl k

/-- 主条目收口：刚插入的键必可查到。
    首元素键与查找键同为 k，经辅证 `beq_refl_gap` 把 `k == k` 判为 true，
    走 lookup 的 then 支；主票与辅证匣条目同票（主绿辅必齐，辅齐主必收）。 -/
theorem lookup_cons_hit_gap {α β : Type} [BEq α] [LawfulBEq α]
    (k : α) (v : β) (rest : Assoc α β) :
    lookup k ((k, v) :: rest) = some v := by
  simp [lookup, beq_refl_gap]

/-- 卡点（保留）：键表长度与表长一致 -/
theorem keys_length_gap {α β : Type} (m : Assoc α β) :
    (keys m).length = m.length := by
  sorry

end Lemmastep.MapStep
